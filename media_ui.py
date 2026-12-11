"""Explicit save/open controls; no AI generation or automatic file downloads."""

import streamlit as st

from cloud_storage import CloudStorageError, list_media, load_media, save_audio, save_video
from audio_metadata import version_metadata
from audio_playback import play_audio
from download_ui import download_file


def _saved():
    # Refresh the index explicitly after a save. Cached bytes are session-only.
    st.session_state.pop("saved_media_index", None)
    st.success("Saved to this project. Open it below in Project library.")


def save_audio_button(project, result, *, key, label="Save audio to project"):
    if st.button(label, key=key):
        try:
            with st.spinner("Saving your audio…"):
                save_audio(
                    st.session_state["firebase_session"], project["id"], result["data"],
                    filename=result["filename"], mime=result["mime"],
                    prompt=result.get("prompt", ""), duration=result.get("duration"),
                    source=result.get("source", "generated"),
                    metadata=version_metadata(result),
                )
        except CloudStorageError as error:
            st.error(str(error))
        except Exception:
            st.error("The save could not be confirmed. Retry the same file and details later.")
        else:
            _saved()


def save_video_button(project, video_bytes, *, filename, key, prompt="", source="preview"):
    if st.button("Save video preview to project", key=key):
        try:
            with st.spinner("Saving your video preview…"):
                save_video(
                    st.session_state["firebase_session"], project["id"], video_bytes,
                    filename=filename, prompt=prompt, source=source,
                )
        except CloudStorageError as error:
            st.error(str(error))
        except Exception:
            st.error("The save could not be confirmed. Retry the same file and details later.")
        else:
            _saved()


def show_saved_media(project):
    """Call only after require_workspace() has verified the current identity."""
    with st.expander("Project library", expanded=False):
        st.caption("Your project’s audio and video files. Open a file to play, edit or download it.")
        index = st.session_state.get("saved_media_index")
        if index and index.get("project_id") != project["id"]:
            st.session_state.pop("saved_media_index", None)
            st.session_state.pop("opened_saved_media", None)
            index = None
        if st.button("Refresh library" if index else "Load library", key="load_saved_media_index"):
            try:
                records = list_media(st.session_state["firebase_session"], project["id"])
            except CloudStorageError as error:
                st.error(str(error))
            except Exception:
                st.error("The file list could not be loaded. Try again later.")
            else:
                index = {"project_id": project["id"], "records": records}
                st.session_state["saved_media_index"] = index

        if index is None:
            st.caption("Choose Load library to see this project's audio and video.")
            return
        records = index["records"]
        if not records:
            st.caption("No saved files yet. Generated audio, uploads and completed versions are saved here automatically.")
            return
        st.caption(f"Showing {len(records)} saved file(s), up to 50 per list.")
        lookup = {record["id"]: record for record in records}
        if st.session_state.get("saved_media_choice") not in lookup:
            st.session_state.pop("saved_media_choice", None)
        if len(lookup) == 1:
            selected = next(iter(lookup))
            st.caption(f"Saved file: {lookup[selected].get('version_name') or lookup[selected]['filename']}")
        else:
            selected = st.selectbox(
                "Choose a file", options=list(lookup), key="saved_media_choice",
                format_func=lambda key: (
                    f"{lookup[key].get('version_name') or lookup[key]['filename']} · {lookup[key]['source']} · {key[:6]}"
                ),
            )
        if st.button("Open file", key="open_saved_media"):
            try:
                with st.spinner("Opening your saved file…"):
                    saved = load_media(
                        st.session_state["firebase_session"], project["id"], selected,
                    )
            except CloudStorageError as error:
                st.session_state.pop("opened_saved_media", None)
                st.error(str(error))
            except Exception:
                st.session_state.pop("opened_saved_media", None)
                st.error("This file could not be opened. Try again later.")
            else:
                st.session_state["opened_saved_media"] = saved

        saved = st.session_state.get("opened_saved_media")
        if saved and saved.get("project_id") == project["id"] and saved.get("id") == selected:
            st.write(f"Opened: {saved['filename']}")
            if saved["kind"] == "audio":
                play_audio(saved)
                st.caption(f"Mood: {saved.get('mood') or 'Unspecified'}")
                if saved.get("parent_version_id"):
                    st.caption(f"Revised from: {saved['parent_version_id']}")
                if saved.get("feedback"):
                    st.write("Revision request:", saved["feedback"])
            else:
                st.video(saved["data"])
            download_file(
                st, 'Download file', saved['data'], file_name=saved['filename'],
                mime=saved['mime'], key='download_saved_media', identity=project['id'],
                suggested_name=saved.get('name') or saved.get('version_name'),
            )
            if saved.get("prompt"):
                st.text_area("Saved audio prompt", value=saved["prompt"], disabled=True, key=f"saved_prompt_{selected}")
