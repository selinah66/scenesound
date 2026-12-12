"""Restore the existing short-lived verified login after a tab reload.

Browser values are untrusted: Firebase and the revocable server-session record
still authorize every private read/write. No password or refresh token is kept.

When deployed behind an HTTPS auth proxy that sets an HttpOnly + Secure session
cookie, this bridge reads that cookie from Streamlit's request context without
storing credentials in browser sessionStorage.
"""
import base64
from collections.abc import Mapping, MutableMapping
from functools import lru_cache
import json
import os
from pathlib import Path
import time
from uuid import uuid4

PREFIX = '_auth_bridge_'
KEY = PREFIX + 'widget'
DEFAULT_COOKIE_NAME = 'scenesound_session'


def bridge_state(state):
    return {k: v for k, v in state.items() if k.startswith(PREFIX) and k != KEY}


def _config_flag(name):
    value = os.environ.get(name)
    if value is None:
        try:
            import streamlit as st
            value = st.secrets.get(name)
        except Exception:
            value = None
    return value


def cookie_name():
    configured = _config_flag('SCENESOUND_SESSION_COOKIE_NAME')
    if isinstance(configured, str) and configured.strip() and len(configured.strip()) <= 64:
        return configured.strip()
    return DEFAULT_COOKIE_NAME


def httponly_cookie_required():
    raw = _config_flag('SCENESOUND_REQUIRE_HTTPONLY_COOKIE')
    if isinstance(raw, bool):
        return raw
    return isinstance(raw, str) and raw.strip().lower() in {'1', 'true', 'yes', 'on'}


def _request_cookies(cookies=None):
    if cookies is not None:
        return cookies
    try:
        import streamlit as st
        return getattr(getattr(st, 'context', None), 'cookies', None) or {}
    except Exception:
        return {}


def _cookie_session(cookies=None):
    raw = _request_cookies(cookies).get(cookie_name())
    if isinstance(raw, str) and 1 <= len(raw.strip()) <= 16000:
        return {'session_cookie': raw.strip()}
    return None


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


def _query_params_obj(query_params=None):
    if query_params is not None:
        return query_params
    try:
        import streamlit as st
        params = getattr(st, 'query_params', None)
        return params if isinstance(params, Mapping) else None
    except Exception:
        return None


def query_project(query_params=None):
    params = _query_params_obj(query_params)
    if not isinstance(params, Mapping):
        return None
    raw = params.get('project')
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    return _project(raw)


def set_query_project(project_id, query_params=None):
    params = _query_params_obj(query_params)
    if not isinstance(params, MutableMapping):
        return
    clean = _project(project_id)
    if clean:
        if params.get('project') != clean:
            params['project'] = clean
    elif 'project' in params:
        del params['project']


def queue_save(state, session, project_id=None):
    if httponly_cookie_required() or (isinstance(session, dict) and session.get('session_cookie')):
        state.pop(PREFIX + 'command', None)
        state[PREFIX + 'ready'] = True
        return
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
    state[PREFIX + 'ready'] = httponly_cookie_required()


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


def sync_browser_session(state, renderer=None, cookies=None, query_params=None):
    """Return False until the current read/write/clear is acknowledged."""
    cookie_session = _cookie_session(cookies)
    if (cookie_session is not None
            and (not state.get('firebase_session') or httponly_cookie_required())
            and state.get(PREFIX + 'command', {}).get('action') != 'clear'):
        state['firebase_session'] = cookie_session
        state[PREFIX + 'cookie_mode'] = True
        state[PREFIX + 'ready'] = True
        if not state.get('active_project_id'):
            if project_id := query_project(query_params):
                state['active_project_id'] = project_id
        return True
    if httponly_cookie_required():
        state[PREFIX + 'cookie_mode'] = True
        state[PREFIX + 'ready'] = True
        return True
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
                if project_id := (_project(record.get('project_id')) or query_project(query_params)):
                    state['active_project_id'] = project_id
    return True
