"""Explicit generation and saved-result preview controls."""
import streamlit as st

from generation_ui import generation_controls
from comparison_ui import remember_completed
from media_ui import save_audio_button
from studio_state import inputs, signature
from video_preview_ui import show_video_preview


def render(project, root, pages):
    state = inputs(st.session_state, project["id"])
    st.header("Generate & preview")
    st.caption("Create a soundtrack from your reviewed prompt, then hear it with your scene.")
    if state["prompt"] is None:
        st.info("Build a prompt on Scene & prompt, or try the sample audio below.")
        st.page_link(pages["scene"], label="← Prepare your scene and prompt")
    else:
        with st.expander("Reviewed request", expanded=True):
            st.write(state["prompt"])
            st.caption(f"{state['mood']} · {state['audio_type']} · {state['duration']} seconds")
            st.page_link(pages["scene"], label="Edit scene or prompt")
    video_info = st.session_state.get("uploaded_video_probe")
    with st.container(key="soundtrack_panel"):
        st.caption("Generate submits a new API request and uses credits. Playback, downloads and previews reuse existing audio.")
        generation_controls(project, state["prompt"], state["duration"], signature(state))
        result = st.session_state.get("audio_result")
        if result:
            remember_completed(project, result)
            st.subheader(result.get("version_name") or "Last completed audio")
            earlier_settings = bool(result.get("signature")) and tuple(result["signature"]) != signature(state)
            if earlier_settings or result.get("prompt") != state["prompt"]:
                st.info("This saved audio belongs to an earlier request. Your current prompt is shown above.")
            st.audio(result["data"], format=result["mime"])
            st.download_button("Download audio", result["data"], file_name=result["filename"], mime=result["mime"])
            st.caption("Saved privately in this project. Open Saved project files in the sidebar to retrieve it later.")
            show_video_preview(state["video"], result["data"], project, "generated", video_info=video_info, request=result)
        if st.button("Try sample audio (no API call)"):
            try:
                data = (root / "data/test_audio.mp3").read_bytes()
                if not data:
                    raise ValueError("The sample MP3 is empty.")
                st.session_state["test_audio_result"] = data
            except (OSError, ValueError):
                st.error("The sample audio is unavailable. Restore data/test_audio.mp3.")
        if sample := st.session_state.get("test_audio_result"):
            st.subheader("Sample audio")
            st.audio(sample, format="audio/mpeg")
            st.download_button("Download sample audio", sample, file_name="scenesound_test.mp3", mime="audio/mpeg")
            save_audio_button(project, {"data": sample, "filename": "scenesound_test.mp3", "mime": "audio/mpeg", "source": "sample"},
                              key="save_sample_audio", label="Save sample audio to project")
            show_video_preview(state["video"], sample, project, "test", video_info=video_info)
    st.page_link(pages["edit"], label="Continue to Edit soundtrack →")
    st.page_link(pages["compare"], label="Compare existing versions →")
