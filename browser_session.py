"""Restore the existing short-lived verified login after a tab reload.

Browser values are untrusted: Firebase and the revocable server-session record
still authorize every private read/write. No password or refresh token is kept.
"""
import base64
from functools import lru_cache
import json
from pathlib import Path
import time
from uuid import uuid4

PREFIX = '_auth_bridge_'
KEY = PREFIX + 'widget'


def bridge_state(state):
    return {k: v for k, v in state.items() if k.startswith(PREFIX) and k != KEY}


def _session(value):
    if not isinstance(value, dict):
        return None
    if any(not isinstance(value.get(k), str) or not 1 <= len(value[k]) <= limit
           for k, limit in (('id_token', 16000), ('session_token', 256))):
        return None
    return {k: value[k] for k in ('id_token', 'session_token')}


def _expired(session):
    # Only an early rejection of an expired token, never proof of identity.
    try:
        segment = session['id_token'].split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + '=' * (-len(segment) % 4)))
        return float(claims['exp']) <= time.time()
    except (ValueError, KeyError, IndexError, TypeError):
        return False  # The backend will reject malformed/unverifiable tokens.


def _project(value):
    return value if isinstance(value, str) and 1 <= len(value) <= 200 and '/' not in value else None


def queue_save(state, session, project_id=None):
    clean = _session(session)
    if clean is None:
        raise ValueError('A valid sign-in is needed before remembering a session.')
    state[PREFIX + 'command'] = {
        'id': uuid4().hex, 'action': 'write',
        'record': {'schema': 1, 'session': clean, 'project_id': _project(project_id)},
    }
    state[PREFIX + 'ready'] = False


def queue_clear(state):
    state[PREFIX + 'command'] = {'id': uuid4().hex, 'action': 'clear'}
    state[PREFIX + 'ready'] = False


def ready(state):
    return bool(state.get(PREFIX + 'ready'))


@lru_cache(maxsize=1)
def _component():
    from streamlit.components.v1 import declare_component
    return declare_component('scenesound_browser_session', path=str(Path(__file__).parent / 'browser_session_frontend'))


def _render(command):
    import streamlit as st
    with st.container(key='browser_session_bridge'):
        return _component()(command=command, key=KEY, default=None)


def sync_browser_session(state, renderer=None):
    """Return False until the current read/write/clear is acknowledged."""
    if PREFIX + 'command' not in state:
        if _session(state.get('firebase_session')):
            queue_save(state, state['firebase_session'], state.get('active_project_id'))
        else:
            state[PREFIX + 'command'] = {'id': uuid4().hex, 'action': 'read'}
    command = state[PREFIX + 'command']
    response = (renderer or _render)(command)
    if state.get(PREFIX + 'bypass'):
        state[PREFIX + 'ready'] = True
        return True
    if state.get(PREFIX + 'done') == command['id']:
        state[PREFIX + 'ready'] = True
        return True
    if not isinstance(response, dict) or response.get('id') != command['id']:
        state[PREFIX + 'ready'] = False
        return False
    state[PREFIX + 'done'] = command['id']
    state[PREFIX + 'ready'] = True
    if response.get('error'):
        state[PREFIX + 'notice'] = 'Your browser could not remember this sign-in. You can still use this visit.'
        return True
    state.pop(PREFIX + 'notice', None)
    if command['action'] == 'read' and not state.get('firebase_session'):
        record = response.get('record')
        if isinstance(record, dict) and record.get('schema') == 1:
            session = _session(record.get('session'))
            if session and not _expired(session):
                state['firebase_session'] = session
                if project_id := _project(record.get('project_id')):
                    state['active_project_id'] = project_id
    return True
