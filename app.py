"""SceneSound: public home, a three-step studio and optional audio tools."""
from pathlib import Path
import streamlit as st
from audio_catalog import audio_records
from comparison_ui import remember_completed
from editing_workspace import show_sound_workspace
from firebase_ui import require_workspace
from media_ui import show_saved_media
from studio_pages import home, scene, generate, preview, edit, compare
from studio_state import inputs
from ui.components import intro, closing, load_styles
from video_preview_ui import inspect_uploaded_video

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='SceneSound · Sound studio', page_icon='🎬', layout='wide')
load_styles(ROOT)
project = None
pages = {
    'home': st.Page(lambda: home.render(None, ROOT, pages), title='Home', url_path='home', default=True),
    'scene': st.Page(lambda: scene.render(project, ROOT, pages), title='1 · Describe scene', url_path='scene'),
    'generate': st.Page(lambda: generate.render(project, ROOT, pages), title='2 · Generate audio', url_path='generate'),
    'preview': st.Page(lambda: preview.render(project, ROOT, pages), title='3 · Preview & export', url_path='preview'),
    'edit': st.Page(lambda: edit.render(project, ROOT, pages), title='Editor (optional)', url_path='edit'),
    'compare': st.Page(lambda: compare.render(project, ROOT, pages), title='Compare (optional)', url_path='compare'),
}
current = st.navigation(list(pages.values()), position='top')
with st.container(key='studio_brand_row'):
    intro(paged=True)
is_home = current.url_path in ('', 'home')
if is_home:
    # No authentication, project listing or private-media work on the home page.
    current.run()
else:
    project = require_workspace()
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
        show_saved_media(project)
    if result := st.session_state.get('audio_result'):
        remember_completed(project, result)
    st.html('<style>.st-key-studio_editor_mount{' + ('display:block' if editing else 'display:none') + '}</style>')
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
closing(paged=True)
