"""Owner-checked project drafts, revision metadata and editor organization.

Only plain, bounded JSON metadata is stored here. Audio/video remain in the
private media store. A write precondition prevents silently overwriting another
browser's changes.
"""
from copy import deepcopy
from hashlib import sha256
import json
import math

from firebase_admin import firestore
from google.api_core.exceptions import AlreadyExists, FailedPrecondition, PreconditionFailed
from firebase_backend import BackendError, _clients, get_project
from studio_state import DEFAULTS, inputs

class ProjectConflict(BackendError):
    """A newer saved revision must be reloaded before this draft can be saved."""
    is_conflict = True


MAX_STATE_BYTES = 600_000
HISTORY_FIELDS = {
    'version', 'version_id', 'generation_id', 'parent_version', 'parent_version_id', 'id', 'attempt_id',
    'filename', 'mime', 'duration', 'signature', 'scene', 'mood', 'audio_type', 'prompt', 'source',
    'preferences_snapshot', 'feedback_from_parent', 'feedback', 'revision_detail', 'version_name', 'created_at', 'name', 'status',
}
BRIEF_FIELDS = {'scene', 'mood', 'custom_mood', 'audio_type', 'duration', 'intensity', 'enhancement_notes', 'prompt', 'chosen_ids', 'video_media_id'}
ACTIVE_FIELDS = {'active_parent_version_id', 'active_feedback_text', 'active_feedback_struct', 'retained_preferences'}

# Earlier studio_state.py releases omit newer fields such as video_media_id.
# Supply defaults for absent fields only. Existing/saved values still pass the
# same validation; database failures must never be treated as an empty project.
BRIEF_FALLBACKS = {
    'scene': '', 'mood': 'Tense', 'custom_mood': '',
    'audio_type': 'Ambience', 'duration': 10, 'intensity': 1,
    'enhancement_notes': '', 'prompt': None, 'chosen_ids': [],
    'video_media_id': None,
}


def _brief_defaults():
    return {
        key: deepcopy(DEFAULTS.get(key, BRIEF_FALLBACKS[key]))
        for key in BRIEF_FIELDS
    }


def _plain(value, depth=0):
    if depth > 7:
        raise BackendError('Project details are nested too deeply.')
    if value is None or type(value) in (bool, int):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, str) and len(value) <= 12000:
        return value
    if isinstance(value, (tuple, list)) and len(value) <= 200:
        return [_plain(item, depth + 1) for item in value]
    if isinstance(value, dict) and len(value) <= 200:
        if any(not isinstance(key, str) or len(key) > 200 or key in ('__proto__', 'constructor', 'prototype') for key in value):
            raise BackendError('Use short text keys for project details.')
        return {key: _plain(item, depth + 1) for key, item in value.items()}
    raise BackendError('Project details contain unsupported or oversized values.')


def validate_state(data):
    if not isinstance(data, dict) or set(data) - {'brief', 'history', 'active'}:
        raise BackendError('Invalid saved project state.')
    clean = _plain(data)
    brief = clean.setdefault('brief', {})
    if not isinstance(brief, dict) or set(brief) - BRIEF_FIELDS:
        raise BackendError('Invalid scene settings.')
    merged = {**_brief_defaults(), **brief}
    limits = {'scene': 10000, 'mood': 80, 'custom_mood': 80, 'enhancement_notes': 5000}
    if any(not isinstance(merged[key], str) or len(merged[key]) > limit for key, limit in limits.items()):
        raise BackendError('Keep scene, mood and extra instructions within their input limits.')
    if merged['prompt'] is not None and (not isinstance(merged['prompt'], str) or len(merged['prompt']) > 10000):
        raise BackendError('Keep the prompt under 10,001 characters.')
    if merged['audio_type'] not in ('Ambience', 'Sound effect', 'Instrumental music'):
        raise BackendError('Choose a supported audio type.')
    video_id = merged.get('video_media_id')
    if video_id is not None and (not isinstance(video_id, str) or len(video_id) != 64 or any(c not in '0123456789abcdef' for c in video_id)):
        raise BackendError('Choose valid saved footage.')
    if type(merged['duration']) is not int or not 5 <= merged['duration'] <= 20:
        raise BackendError('Choose an audio duration from 5 to 20 seconds.')
    if type(merged['intensity']) is not int or merged['intensity'] not in (0, 1, 2):
        raise BackendError('Choose a supported intensity.')
    if not isinstance(merged['chosen_ids'], list) or any(not isinstance(item, str) or len(item) > 200 for item in merged['chosen_ids']):
        raise BackendError('Choose valid sound reference IDs.')
    clean['brief'] = merged
    history = clean.setdefault('history', [])
    if not isinstance(history, list) or len(history) > 100:
        raise BackendError('A project can restore up to 100 revision records.')
    for row in history:
        if not isinstance(row, dict) or set(row) - HISTORY_FIELDS or not isinstance(row.get('version_id'), str):
            raise BackendError('Invalid version-history details.')
        if type(row.get('version')) is not int or row['version'] < 1:
            raise BackendError('Invalid version number.')
        for key, limit in {'version_id':200, 'generation_id':200, 'parent_version_id':200,
                           'prompt':10000, 'scene':10000, 'mood':80, 'version_name':100, 'name':100,
                           'filename':160, 'mime':80, 'feedback':10000}.items():
            if row.get(key) is not None and (not isinstance(row[key], str) or len(row[key]) > limit):
                raise BackendError('A version-history field exceeds its supported limits.')
    active = clean.setdefault('active', {})
    if not isinstance(active, dict) or set(active) - ACTIVE_FIELDS:
        raise BackendError('Invalid revision preferences.')
    if len(json.dumps(clean, allow_nan=False).encode()) > MAX_STATE_BYTES:
        raise BackendError('Project history is too large. Export a backup and start a new project.')
    return clean


def validate_library(data):
    if not isinstance(data, dict) or set(data) - {'bins', 'assignments', 'names'}:
        raise BackendError('Invalid mood organization.')
    clean = _plain(data)
    bins = clean.setdefault('bins', [])
    if not isinstance(bins, list) or len(bins) > 24:
        raise BackendError('Use up to 24 mood bins.')
    ids, labels = set(), set()
    for row in bins:
        if (not isinstance(row, list) or len(row) != 2 or any(not isinstance(item, str) for item in row)
                or not 1 <= len(row[0]) <= 80 or not 1 <= len(row[1].strip()) <= 48
                or row[0] in ids or row[1].casefold() in labels):
            raise BackendError('Use unique, short mood-bin names.')
        ids.add(row[0]); labels.add(row[1].casefold())
    if bins and 'unsorted' not in ids:
        raise BackendError('Keep the default Unsorted bin available.')
    for field in ('assignments', 'names'):
        values = clean.setdefault(field, {})
        if not isinstance(values, dict) or len(values) > 150:
            raise BackendError('Too many organized soundtrack entries.')
        for key, value in values.items():
            if not isinstance(value, str) or not 1 <= len(value) <= 100:
                raise BackendError('Use short soundtrack names and mood labels.')
            if field == 'assignments' and value not in ids:
                raise BackendError('Choose an existing mood bin.')
    return clean


def _context(session, project_id, kind):
    project = get_project(session, project_id)
    _, db = _clients()
    ref = db.collection('projects').document(project_id).collection('workspace').document(kind)
    return project, db, ref


def load_document(session, project_id, kind='state'):
    if kind not in ('state', 'library'):
        raise BackendError('Choose a supported project document.')
    project, _, ref = _context(session, project_id, kind)
    try:
        snapshot = ref.get(timeout=15, retry=None)
        record = snapshot.to_dict() or {}
    except Exception:
        raise BackendError('Saved project details could not be loaded. Retry before editing.') from None
    if not record:
        return None, None
    if record.get('owner_id') != project['owner_id'] or record.get('project_id') != project_id:
        raise BackendError('Project details not found or access denied.')
    validate = validate_state if kind == 'state' else validate_library
    return validate(record['data']), snapshot.update_time


def save_document(session, project_id, data, expected_version, kind='state'):
    if kind not in ('state', 'library'):
        raise BackendError('Choose a supported project document.')
    validate = validate_state if kind == 'state' else validate_library
    clean = validate(data)
    project, db, ref = _context(session, project_id, kind)
    record = {'owner_id': project['owner_id'], 'project_id': project_id, 'schema_version': 1,
              'updated_at': firestore.SERVER_TIMESTAMP, 'data': clean}
    try:
        if expected_version is None:
            result = ref.create(record, timeout=15, retry=None)
        else:
            result = ref.update(record, option=db.write_option(last_update_time=expected_version), timeout=15, retry=None)
    except (AlreadyExists, FailedPrecondition, PreconditionFailed):
        raise ProjectConflict('This project changed in another browser. Keep a copy of your local prompt and completed audio, then reload the saved project before saving again.') from None
    except Exception:
        raise BackendError('The project save could not be confirmed. Use Retry saving; no audio was generated.') from None
    return result.update_time


def capture(session, project_id):
    state = inputs(session, project_id)
    defaults = _brief_defaults()
    records = session.get('_studio_version_history', {}).get(project_id, [])
    history = [{key: value for key, value in row.items() if key in HISTORY_FIELDS} for row in records]
    return validate_state({'brief': {key: state.get(key, defaults[key]) for key in BRIEF_FIELDS},
                           'history': history, 'active': {key: session[key] for key in ACTIVE_FIELDS if key in session}})


def restore(session, project_id, data):
    clean = validate_state(data)
    state = inputs(session, project_id)
    state.update(deepcopy(clean['brief']))
    if state['prompt'] is not None:
        session['prompt_draft'] = state['prompt']
    versions = [{**deepcopy(row), 'project_id': project_id} for row in clean['history']]
    session.setdefault('_studio_version_history', {})[project_id] = versions
    session['audio_versions'] = versions
    for field in ACTIVE_FIELDS:
        session.pop(field, None)
    session.update(deepcopy(clean['active']))


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def initialize(session, project_id):
    if session.get('_workspace_loaded') == project_id:
        return
    data, version = load_document(session['firebase_session'], project_id)
    library, library_version = load_document(session['firebase_session'], project_id, 'library')
    from cloud_storage import list_media
    saved = list_media(session['firebase_session'], project_id, kind='audio', limit=100)
    if data is None:
        data = capture(session, project_id)
    before = fingerprint(data)
    by_id = {row['version_id']: row for row in data['history']}
    for media in reversed(saved):
        identity = str(media.get('generation_id') or media.get('edit_id') or media['id'])
        if identity not in by_id:
            if len(data['history']) >= 100:
                break
            row = {'version_id': identity, 'version': max((r['version'] for r in data['history']), default=0) + 1,
                   'status': 'completed', 'preferences_snapshot': {}}
            data['history'].append(row); by_id[identity] = row
        row = by_id[identity]
        for field in HISTORY_FIELDS - {'created_at', 'version', 'version_id', 'signature', 'preferences_snapshot', 'feedback_from_parent'}:
            if field in media: row[field] = media[field]
    if data is not None:
        restore(session, project_id, data)
    session['_workspace_loaded'] = project_id
    session['_workspace_version'] = version
    # Newly discovered saved files will be captured on the next metadata save.
    session['_workspace_hash'] = before if version is not None else None
    session[f'{project_id}_editor_library'] = library or {}
    session[f'{project_id}_editor_library_version'] = library_version


def sync(session, project_id):
    if session.get('_workspace_loaded') != project_id:
        return False
    data = capture(session, project_id)
    digest = fingerprint(data)
    if digest == session.get('_workspace_hash'):
        return False
    session['_workspace_version'] = save_document(session['firebase_session'], project_id, data, session.get('_workspace_version'))
    session['_workspace_hash'] = digest
    session.pop('_workspace_save_error', None)
    return True


def sync_library_media(session, project_id, library):
    """Keep saved-file mood filters/names consistent with the editor's bins."""
    from cloud_storage import list_media, update_audio_metadata
    labels = dict(library['bins'])
    for media in list_media(session, project_id, kind='audio', limit=100):
        stable = str(media.get('generation_id') or media.get('edit_id') or media['id'])
        changes = {}
        bin_id = library['assignments'].get(stable)
        if bin_id in labels and media.get('mood') != labels[bin_id]:
            changes['mood'] = labels[bin_id]
        name = library['names'].get(stable)
        if name and media.get('version_name') != name:
            changes['version_name'] = name
        if changes:
            update_audio_metadata(session, project_id, media['id'], changes)


def apply_library_labels(session, project_id, library):
    """Refresh names/moods in the open players, history and comparison tray."""
    labels = dict(library['bins'])
    rows = [session.get(key) for key in ('audio_result', 'opened_saved_media', 'studio_selected_audio')]
    rows += session.get('audio_versions', []) + session.get('edited_audio_versions', [])
    rows += session.get('_studio_version_history', {}).get(project_id, [])
    comparison = session.get('comparison_workspace') or {}
    if comparison.get('project_id') == project_id:
        rows += list(comparison.get('versions', {}).values())
    for row in rows:
        if not isinstance(row, dict) or row.get('project_id', project_id) != project_id:
            continue
        stable = str(row.get('generation_id') or row.get('edit_id') or row.get('id') or row.get('version_id') or '')
        bin_id = library['assignments'].get(stable)
        if bin_id in labels:
            row['mood'] = labels[bin_id]
        if name := library['names'].get(stable):
            row.update(name=name, version_name=name)
