"""SceneSound pages. Run: python -m streamlit run app.py"""
from pathlib import Path

import streamlit as st

from comparison_ui import remember_completed
from editing_workspace import show_sound_workspace
from firebase_ui import require_workspace
from media_ui import show_saved_media
from studio_pages import scene, generate, edit, compare
from studio_state import inputs
from ui.components import intro, hero, closing, load_styles
from video_preview_ui import inspect_uploaded_video

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="SceneSound · Sound studio", page_icon="🎬", layout="wide")
load_styles(ROOT)
intro(paged=True)
if not st.session_state.get("firebase_session"):
    hero(paged=True)
project = require_workspace()  # Authorization runs before any private page.
state = inputs(st.session_state, project["id"])

pages = {
    "scene": st.Page(lambda: scene.render(project, ROOT, pages), title="Scene & prompt", url_path="scene", default=True),
    "generate": st.Page(lambda: generate.render(project, ROOT, pages), title="Generate & preview", url_path="generate"),
    "edit": st.Page(lambda: edit.render(project, ROOT, pages), title="Edit soundtrack", url_path="edit"),
    "compare": st.Page(lambda: compare.render(project, ROOT, pages), title="Compare & export", url_path="compare"),
}
current = st.navigation(list(pages.values()), position="top")
editing = current.url_path == "edit"

# Keep supported mix/comparison widgets between pages. File-uploader values
# must not be assigned; their bytes already live in the project session model.
for key in list(st.session_state):
    preview_setting = (key.startswith("preview_") and key.endswith(("_length", "_volume", "_fade", "_keep_original")))
    comparison_setting = (key in ("comparison_tray", "comparison_mood_filter", "comparison_library_selection")
                          or key.startswith(("comparison_length_", "comparison_favorite_", "version_name_")))
    if preview_setting or comparison_setting:
        st.session_state[key] = st.session_state[key]

st.subheader(f"Project: {project['title']}")
st.caption("Scene → Generate → Edit → Compare. Your footage, prompt and completed audio stay available as you move between pages.")
with st.sidebar:
    show_saved_media(project)
    info = inspect_uploaded_video(state["video"])

# Register the current result before a controller can rerun/replace it.
if result := st.session_state.get("audio_result"):
    remember_completed(project, result)

# Emit the same editor container/component from this common entry point on
# every rerun. Only visibility changes, preserving its browser-side timeline.
# Keep these root containers in a fixed order when adding page content.
st.html('<style>.st-key-studio_editor_mount{' + ("display:block" if editing else "display:none") + '}</style>')
with st.container(key="studio_page_content"):
    current.run()

with st.container(key="studio_editor_mount"):
    generated = st.session_state.get("audio_result")
    completed = [generated, *reversed(st.session_state.get("audio_versions", [])),
                 *reversed(st.session_state.get("edited_audio_versions", []))]
    if sample := st.session_state.get("test_audio_result"):
        completed.append({"data": sample, "name": "Sample soundtrack", "filename": "sample.mp3", "mime": "audio/mpeg"})
    show_sound_workspace(project, completed=completed, video=state["video"], video_info=info,
                         video_name=state["video_name"], opened=st.session_state.get("opened_saved_media"), active=editing)

with st.container(key="studio_page_actions"):
    if editing:
        st.page_link(pages["compare"], label="Continue to Compare & export →")
    elif current.url_path == "compare":
        st.page_link(pages["edit"], label="← Return to soundtrack editing")
closing(paged=True)
