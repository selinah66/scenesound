"""Portable owner-authorized project archives, without secrets, roles or live jobs."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

from audio_metadata import validate_metadata, version_metadata
from cloud_storage import list_media, load_media, save_audio, save_video
from firebase_backend import BackendError, create_project, get_project
from project_state import load_document, save_document, validate_state, validate_library

MAX_BACKUP_BYTES = 100 * 1024 * 1024
MAX_FILES = 99
MIMES = {'audio/mpeg':'.mp3','audio/wav':'.wav','audio/ogg':'.ogg','audio/flac':'.flac','audio/mp4':'.m4a','video/mp4':'.mp4'}


def export_project(session, project_id, *, workspace=None):
    project = get_project(session, project_id)
    state, _ = load_document(session, project_id)
    library, _ = load_document(session, project_id, 'library')
    state = validate_state(workspace if workspace is not None else (state or {}))
    records = list_media(session, project_id, limit=100)
    if len(records) > MAX_FILES:
        raise BackendError('Project backups support up to 99 saved files. Use a smaller project.')
    if sum(row['size_bytes'] for row in records) > MAX_BACKUP_BYTES - 2_000_000:
        raise BackendError('Keep project backup media below 98 MB. Download larger files separately.')
    output = BytesIO()
    manifest = {'format':'scenesound-project', 'schema_version':1, 'title':project['title'],
                'workspace':state, 'library':validate_library(library or {}), 'media':[]}
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for index, row in enumerate(records):
            saved = load_media(session, project_id, row['id'])
            name = f"media/{index:03d}{MIMES[saved['mime']]}"
            archive.writestr(name, saved['data'])
            manifest['media'].append({
                'archive_path':name, 'previous_id':saved['id'], 'filename':saved['filename'],
                'mime':saved['mime'], 'prompt':saved.get('prompt',''), 'duration':saved.get('duration'),
                'source':saved.get('source','saved'), 'sha256':sha256(saved['data']).hexdigest(),
                'metadata':version_metadata(saved) if saved['kind']=='audio' else {},
            })
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, allow_nan=False))
    if output.tell() > MAX_BACKUP_BYTES:
        raise BackendError('This project backup exceeds 100 MB.')
    return output.getvalue()


def inspect_backup(data):
    """Validate all names, sizes, metadata and checksums before creating anything."""
    if not isinstance(data, bytes) or not data or len(data) > MAX_BACKUP_BYTES:
        raise BackendError('Choose a SceneSound project ZIP no larger than 100 MB.')
    try:
        with ZipFile(BytesIO(data)) as archive:
            names = archive.namelist()
            if len(names)!=len(set(names)) or len(names)>MAX_FILES+1 or 'manifest.json' not in names:
                raise ValueError()
            for info in archive.infolist():
                path = PurePosixPath(info.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in info.filename or info.is_dir():
                    raise ValueError()
            if sum(info.file_size for info in archive.infolist()) > MAX_BACKUP_BYTES:
                raise ValueError()
            if archive.getinfo('manifest.json').file_size > 1_000_000:
                raise ValueError()
            manifest = json.loads(archive.read('manifest.json'))
            if manifest.get('format')!='scenesound-project' or manifest.get('schema_version')!=1:
                raise ValueError()
            if set(manifest)-{'format','schema_version','title','workspace','library','media'}:
                raise ValueError()
            title=manifest['title']
            if not isinstance(title,str) or not 1<=len(title.strip())<=120:
                raise ValueError()
            manifest['workspace']=validate_state(manifest['workspace'])
            manifest['library']=validate_library(manifest['library'])
            rows=manifest['media']
            if not isinstance(rows,list) or len(rows)>MAX_FILES:
                raise ValueError()
            expected={'manifest.json'}
            files=[]
            for index,row in enumerate(rows):
                mime=row['mime']
                name=f"media/{index:03d}{MIMES[mime]}"
                if row['archive_path']!=name or name not in names:
                    raise ValueError()
                if (not isinstance(row['filename'],str) or not 1 <= len(row['filename']) <= 160
                        or PurePosixPath(row['filename']).name!=row['filename'] or '\\' in row['filename']
                        or any(ord(char)<32 or ord(char)==127 for char in row['filename'])):
                    raise ValueError()
                if not row['filename'].lower().endswith(MIMES[mime]):
                    raise ValueError()
                if not isinstance(row.get('prompt',''),str) or len(row.get('prompt',''))>10000:
                    raise ValueError()
                if not isinstance(row.get('source',''),str) or not 1<=len(row['source'])<=40:
                    raise ValueError()
                duration=row.get('duration')
                if duration is not None and (type(duration) not in (int,float) or not 0<duration<=3600):
                    raise ValueError()
                validate_metadata(row.get('metadata',{}))
                payload=archive.read(name)
                if mime.startswith('audio/') and len(payload)>25*1024*1024:
                    raise ValueError()
                if not payload or sha256(payload).hexdigest()!=row['sha256']:
                    raise ValueError()
                expected.add(name); files.append((row,payload))
            if set(names)!=expected:
                raise ValueError()
            return manifest,files
    except (BadZipFile, KeyError, TypeError, ValueError, RuntimeError, OverflowError, UnicodeError):
        raise BackendError('This is not a valid SceneSound backup, or its files failed checksum verification.') from None


def restore_project(session, data, title=None):
    manifest, files=inspect_backup(data)
    # A new owner-scoped project is created; existing projects and live jobs are never overwritten.
    project_id=create_project(session,title or (manifest['title'][:100]+' (restored)'))
    mapping={}
    try:
        for row,payload in files:
            if row['mime'].startswith('audio/'):
                media_id=save_audio(session,project_id,payload,filename=row['filename'],mime=row['mime'],
                                    prompt=row.get('prompt',''),duration=row.get('duration'),source=row['source'],metadata=row.get('metadata',{}))
            else:
                media_id=save_video(session,project_id,payload,filename=row['filename'],prompt=row.get('prompt',''),
                                    duration=row.get('duration'),source=row['source'])
            mapping[row['previous_id']]=media_id
        state=manifest['workspace']
        historical_ids = {str(row['metadata'].get('generation_id') or row['metadata'].get('edit_id') or row['previous_id']): mapping[row['previous_id']]
                          for row, _ in files}
        for row in state['history']:
            if row.get('id') in mapping: row['id']=mapping[row['id']]
            elif row.get('version_id') in historical_ids: row['id']=historical_ids[row['version_id']]
            if row.get('version_id') in mapping: row['version_id']=mapping[row['version_id']]
            if row.get('parent_version_id') in mapping: row['parent_version_id']=mapping[row['parent_version_id']]
            row.pop('attempt_id',None)
        if state['brief'].get('video_media_id') in mapping:
            state['brief']['video_media_id']=mapping[state['brief']['video_media_id']]
        elif state['brief'].get('video_media_id'):
            state['brief']['video_media_id']=None
        parent_id=state['active'].get('active_parent_version_id')
        if parent_id in mapping: state['active']['active_parent_version_id']=mapping[parent_id]
        for field in ('assignments','names'):
            manifest['library'][field]={mapping.get(key,key):value for key,value in manifest['library'][field].items()}
        save_document(session,project_id,state,None)
        save_document(session,project_id,manifest['library'],None,'library')
    except Exception:
        raise BackendError(f'Restore stopped after creating project {project_id}. Its recovered files remain private. Open it to inspect before retrying; no AI generation was submitted.') from None
    return project_id
