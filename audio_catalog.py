"""Collect completed session/project audio without fetching files or generating."""
from hashlib import sha256


def audio_key(record):
    return str(record.get('id') or record.get('generation_id') or
               sha256(record['data']).hexdigest())


def audio_records(session, project_id):
    candidates = [session.get('studio_selected_audio'), session.get('audio_result'),
                  *reversed(session.get('edited_audio_versions', [])),
                  *reversed(session.get('audio_versions', [])), session.get('opened_saved_media'),
                  session.get('studio_uploaded_audio')]
    records = {}
    for record in candidates:
        if not record or not record.get('data') or record.get('status', 'completed') != 'completed': continue
        if record.get('project_id', project_id) != project_id: continue
        if record.get('kind') not in (None, 'audio'): continue
        records.setdefault(audio_key(record), record)
    return records


def choose_audio(session, record, project_id):
    if not record.get('data') or record.get('project_id', project_id) != project_id:
        raise ValueError('Choose completed audio from this project.')
    session['studio_selected_audio'] = {**record, 'project_id': project_id}


def audio_name(record):
    return record.get('name') or record.get('version_name') or record.get('filename') or 'Soundtrack'
