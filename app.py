"""SceneSound: public home, a three-step studio and optional audio tools."""
from contextlib import nullcontext
from pathlib import Path
from uuid import uuid4
import streamlit as st
from audio_catalog import audio_records
from comparison_ui import remember_completed
from editing_workspace import show_sound_workspace
from firebase_ui import require_workspace, _log_out
from browser_session import sync_browser_session
import firebase_backend as _firebase_backend
from firebase_backend import BackendError
from project_state import initialize, sync
from project_tools_ui import show_project_tools
from media_ui import show_saved_media
from rate_limits import RateLimitExceeded, check_page_rate_limit, request_visitor_key
from studio_pages import home, scene, generate, preview, edit, compare, revisions
from studio_state import inputs
from ui.components import intro, closing, load_styles
from video_preview_ui import inspect_uploaded_video

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='SceneSound · Sound studio', page_icon='🎬', layout='wide')
load_styles(ROOT)
_visitor_fallback = st.session_state.get('firebase_user_id') or st.session_state.setdefault('_rate_limit_visitor', uuid4().hex)
_visitor_key = request_visitor_key(getattr(getattr(st, 'context', None), 'headers', None), fallback=_visitor_fallback)
try:
    check_page_rate_limit(_visitor_key)
except RateLimitExceeded as _rate_error:
    st.error(str(_rate_error))
    st.stop()
_cache_ctx = getattr(_firebase_backend, 'request_cache', None)
with (_cache_ctx() if callable(_cache_ctx) else nullcontext()):
    auth_ready = sync_browser_session(st.session_state)
    project = None
    pages = {
        'home': st.Page(lambda: home.render(None, ROOT, pages), title='Home', url_path='home', default=True),
        'scene': st.Page(lambda: scene.render(project, ROOT, pages), title='1 · Describe scene', url_path='scene'),
        'generate': st.Page(lambda: generate.render(project, ROOT, pages), title='2 · Review & generate', url_path='generate'),
        'preview': st.Page(lambda: preview.render(project, ROOT, pages), title='3 · Video preview & export', url_path='preview'),
        'edit': st.Page(lambda: edit.render(project, ROOT, pages), title='Editor (optional)', url_path='edit'),
        'compare': st.Page(lambda: compare.render(project, ROOT, pages), title='Compare (optional)', url_path='compare'),
    }
    current = st.navigation(list(pages.values()), position='top')
    is_home = current.url_path in ('', 'home')
    with st.container(key='studio_brand_row'):
        brand, account = st.columns([3, 1])
        with brand:
            intro(paged=True)
        with account:
            if st.session_state.get('firebase_session'):
                if is_home and st.session_state.get('active_project_id') and st.button('Continue project', key='header_workspace'):
                    st.switch_page(pages['scene'])
                if st.button('Sign out', key='header_logout'):
                    _log_out()
            elif st.button('Sign in / Create account', key='header_signin'):
                st.switch_page(pages['home'])
    if is_home:
        # Home renders inline sign-in or the current user's project controls.
        current.run()
    else:
        if not auth_ready:
            st.info('Preparing your workspace…')
            st.page_link(pages['home'], label='Go to Home')
            st.stop()
        project = require_workspace(pages['home'])
        try:
            initialize(st.session_state, project['id'])
        except BackendError as error:
            st.error(str(error))
            if st.button('Retry loading project details'):
                st.rerun()
            st.stop()
        except Exception:
            st.error('Saved project details are unavailable. Retry before editing this project.')
            if st.button('Retry project connection'):
                st.rerun()
            st.stop()
        state = inputs(st.session_state, project['id'])
        editing = current.url_path == 'edit'
        for key in list(st.session_state):
            preview_setting = key.startswith('preview_') and key.endswith(('_length','_volume','_fade','_keep_original'))
            comparison_setting = (key in ('comparison_tray','comparison_mood_filter','comparison_library_selection','preview_selected_audio')
                                  or key.startswith(('comparison_length_','comparison_favorite_','version_name_')))
            if preview_setting or comparison_setting:
                st.session_state[key] = st.session_state[key]
        st.caption(f"Project: {project['title']}")
        with st.sidebar:
            save_status = st.empty()
            show_saved_media(project)
            version_history_slot = st.empty()
        if result := st.session_state.get('audio_result'):
            remember_completed(project, result)
        st.html('<style>.st-key-studio_editor_mount{' + ('display:block' if editing else 'display:none') + '}</style>')
        try:
            with st.container(key='studio_page_content'):
                current.run()
            with st.container(key='studio_editor_mount'):
                with st.container(key='editor_video_status'):
                    info = inspect_uploaded_video(state['video']) if editing else st.session_state.get('uploaded_video_probe')
                show_sound_workspace(project, completed=list(audio_records(st.session_state, project['id']).values()),
                                     video=state['video'], video_info=info, video_name=state['video_name'],
                                     opened=st.session_state.get('opened_saved_media'), active=editing)
                if editing:
                    from studio_pages.edit import result_actions
                    result_actions(project, pages)
        finally:
            # A conflict requires an explicit reload; do not keep attempting writes
            # against a version that another browser has already replaced.
            if not st.session_state.get('_workspace_save_conflict'):
                try:
                    sync(st.session_state, project['id'])
                except BackendError as error:
                    st.session_state['_workspace_save_error'] = str(error)
                    st.session_state['_workspace_save_conflict'] = bool(getattr(error, 'is_conflict', False))
                    st.session_state.pop('_workspace_saved_project', None)
                except Exception:
                    st.session_state['_workspace_save_error'] = 'Project autosave could not be confirmed. Retry saving before leaving; keep a copy of your current prompt and completed audio.'
                    st.session_state['_workspace_save_conflict'] = False
                    st.session_state.pop('_workspace_saved_project', None)
                else:
                    st.session_state.pop('_workspace_save_error', None)
                    st.session_state.pop('_workspace_save_conflict', None)
                    st.session_state['_workspace_saved_project'] = project['id']
        # Populate the reserved sidebar slot after saving, never before the attempt.
        with st.sidebar:
            with version_history_slot.container():
                revisions.saved_history_controls(project, pages=pages)
            with save_status.container():
                show_project_tools(project)

    closing(paged=True)
