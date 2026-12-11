"""Save completed media once per content/details change; retry only on request.

The cache is private to Streamlit session state. Backend helpers still verify
identity, ownership and file limits on every actual write. No AI calls occur.
"""
from hashlib import sha256
import json

from audio_metadata import version_metadata


def ensure_saved(state, project_id, record, *, kind='audio', retry=False):
    """Return a confirmed media ID or raise; never mark a failed write saved."""
    from cloud_storage import save_audio, save_video, update_audio_metadata
    if record.get('project_id', project_id) != project_id:
        raise ValueError('Choose media from this project.')
    data = record.get('data')
    if not data:
        raise ValueError('There is no completed media to save.')
    details = version_metadata(record) if kind == 'audio' else {}
    spec = {key: record.get(key) for key in ('filename', 'mime', 'prompt', 'duration', 'source')}
    fingerprint = sha256(data + json.dumps([kind, spec, details], sort_keys=True).encode()).hexdigest()
    cache = state.setdefault('_media_autosave', {}).setdefault(project_id, {})
    entry = cache.get(fingerprint)
    if entry and entry.get('id'):
        record['id'] = entry['id']
        record['project_id'] = project_id
        if not entry.get('metadata_stale'):
            return entry['id']
    if entry and entry.get('failed') and not retry:
        raise ValueError('Automatic save could not be confirmed. Retry saving; your local file is still available.')
    try:
        if kind == 'audio' and record.get('id'):
            media_id = update_audio_metadata(state['firebase_session'], project_id, record['id'], details)
        elif kind == 'audio':
            media_id = save_audio(state['firebase_session'], project_id, data,
                filename=record['filename'], mime=record['mime'], prompt=record.get('prompt', ''),
                duration=record.get('duration'), source=record.get('source', 'uploaded'), metadata=details)
        else:
            media_id = save_video(state['firebase_session'], project_id, data,
                filename=record['filename'], prompt=record.get('prompt', ''),
                duration=record.get('duration'), source=record.get('source', 'uploaded'))
    except Exception:
        cache[fingerprint] = {'failed': True}
        raise
    if kind == 'audio' and details:
        # A -> B -> A is a new metadata write, even if A was saved earlier.
        # Keep content-only upload receipts: re-reading an uploader must not
        # re-upload its bytes or replace an edited name with the original one.
        for receipt in cache.values():
            if receipt.get('id') == media_id:
                previous = receipt.get('details')
                if previous is None or any(
                        field in details and details[field] != value
                        for field, value in previous.items()):
                    receipt['metadata_stale'] = True
    cache[fingerprint] = {'id': media_id, 'details': details}
    record.update(id=media_id, project_id=project_id)
    state.pop('saved_media_index', None)
    state.pop('_comparison_library_index', None)
    return media_id


def autosave_media(project, record, *, key, kind='audio'):
    """UI adapter: saves automatically; a retry button appears only after failure."""
    import streamlit as st
    try:
        with st.spinner('Saving to your project…'):
            media_id = ensure_saved(st.session_state, project['id'], record, kind=kind)
    except Exception:
        st.warning('Automatic save could not be confirmed. Your file is available in this visit; download a copy before leaving.')
        if st.button('Retry saving file', key=key):
            try:
                ensure_saved(st.session_state, project['id'], record, kind=kind, retry=True)
            except Exception:
                st.error('Still unable to confirm the save. Check the project connection and try again.')
            else:
                st.rerun()
        return None
    return media_id
