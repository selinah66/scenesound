"""Run from the repository root: python -m streamlit run prototypes/comparison/app.py"""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mvp.audio import StableAudioError, fetch_audio_result, start_audio_generation
from mvp.prompts import build_prompt
from prototypes.comparison.preview import PreviewError, create_preview, probe_video_duration
from prototypes.comparison.branding import load_styles, header, section, version_heading, footer

st.set_page_config(page_title="SceneSound A/B comparison", page_icon="🎬", layout="wide")
load_styles(REPO_ROOT)
header(REPO_ROOT)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blank_version() -> dict:
    return {
        "generation_id": None, "pending_request": None, "status": "not started",
        "saved_audio": None, "generated_audio": None,
        "preview_bytes": None, "preview_signature": None,
        "error": None, "draft_signature": None, "prompt": "",
    }


def upload_asset(upload) -> dict:
    extension = Path(upload.name).suffix.lower()
    mime = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
            ".aac": "audio/aac", ".ogg": "audio/ogg"}.get(extension, "application/octet-stream")
    return {"data": upload.getvalue(), "mime": mime, "extension": extension or ".bin",
            "filename": upload.name, "source": "saved upload", "request": None}


versions = st.session_state.setdefault("comparison_versions", {"A": blank_version(), "B": blank_version()})
for label, state in versions.items():
    # Preserve completed data when updating from the earlier prototype in the same session.
    for key, value in blank_version().items():
        state.setdefault(key, value)
    if state.get("audio_bytes") and not (state["saved_audio"] or state["generated_audio"]):
        is_generated = state.get("audio_source") == "Stable Audio"
        legacy = {"data": state["audio_bytes"], "mime": "audio/mpeg" if is_generated else None,
                  "extension": ".mp3" if is_generated else ".bin", "filename": "previous-session-audio",
                  "source": state.get("audio_source") or "previous session", "request": None}
        state["generated_audio" if is_generated else "saved_audio"] = legacy
        state["preview_bytes"] = None

with st.container(key="comparison_shared"):
    section("01 / SCENE SETUP", "Shared settings",
            "Use one clip, mood, and duration for both versions. The written description drives generation.",
            "comparison-settings")
    video = st.file_uploader("Upload one short video", type=["mp4", "mov", "m4v"], key="comparison_video")
    video_bytes = video.getvalue() if video is not None else None
    video_id = digest(video_bytes) if video_bytes else None
    probe = st.session_state.get("comparison_video_probe", {})
    if probe.get("id") != video_id:
        probe = {"id": video_id, "duration": None, "error": None}
        if video_bytes:
            try:
                with st.spinner("Checking the video length…"):
                    probe["duration"] = probe_video_duration(video_bytes)
            except PreviewError as error:
                probe["error"] = str(error)
        st.session_state["comparison_video_probe"] = probe
    video_duration = probe.get("duration")
    video_problem = probe.get("error")
    if video_duration is not None and video_duration < 1:
        video_problem = "Use footage at least one second long for this prototype."
    if video_problem:
        st.warning(video_problem)
    elif video_duration is not None:
        st.caption(f"Footage length: {video_duration:.1f} seconds. Both previews start at the beginning.")
    scene = st.text_area("Scene description", value="A rainy nighttime alley with distant traffic", key="comparison_scene")
    shared_left, shared_right = st.columns(2)
    with shared_left:
        mood = st.selectbox("Intended mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"], key="comparison_mood")
        audio_type = st.selectbox("Audio type", ["Instrumental music", "Ambience", "Sound effect"], key="comparison_audio_type")
    with shared_right:
        max_duration = min(30, max(1, math.floor(video_duration))) if video_duration else 30
        duration_key = "comparison_duration"
        if duration_key in st.session_state:
            st.session_state[duration_key] = max(1, min(max_duration, int(st.session_state[duration_key])))
        duration_options = {"min_value": 1, "max_value": max_duration, "key": duration_key}
        if duration_key not in st.session_state:
            duration_options["value"] = min(10, max_duration)
        # A one-second clip has no slider range.
        if max_duration == 1:
            duration = 1
            st.session_state[duration_key] = 1
            st.caption("Preview duration: 1 second.")
        else:
            duration = st.slider("Target duration (seconds)", **duration_options)
        audio_mode = st.radio("Audio source", ["Saved audio (no credits)", "Generate with Stable Audio"],
                              horizontal=True, key="comparison_audio_mode")
        st.caption("Generate submits a paid API request. Playing, downloading, and building previews do not generate new audio.")

styles_by_type = {
    "Instrumental music": ["Sparse piano with low repeating notes", "Sustained low strings with restrained percussion",
                           "Soft pulsing synth with distant piano", "Muted orchestral brass with slow swells"],
    "Ambience": ["Steady rain with distant city traffic", "Close rain drops, hollow alley echoes, and low wind",
                 "Sparse water drips over a quiet urban hum", "Heavy rain with occasional distant thunder"],
    "Sound effect": ["A single metal door creak followed by a soft slam", "Distant footsteps approaching across wet pavement",
                     "A passing car splashing through a puddle", "A brief gust of wind rattling a loose sign"],
}
section("02 / SOUND DIRECTIONS", "Compare two versions",
        "Choose a style for each version, then review the prompts before generating.",
        "comparison-versions")
style_options = styles_by_type[audio_type]
style_cols = st.columns(2)
styles = {}
for label, column, initial in zip(("A", "B"), style_cols, (0, 1)):
    with column:
        styles[label] = st.selectbox(f"Style {label}", style_options, index=initial, key=f"style_{label.lower()}")
if styles["A"] == styles["B"]:
    st.info("Both styles are the same. Choose different styles to compare sound directions.")
if video_bytes:
    st.video(video_bytes, muted=True)
    st.caption("Reference footage starts muted.")

for label in ("A", "B"):
    state = versions[label]
    signature = (scene.strip(), mood, audio_type, duration, styles[label])
    if state["draft_signature"] != signature:
        state["prompt"] = (f"{build_prompt(scene, mood, audio_type, duration, [])}\n"
                           f"Musical / sound style: {styles[label]}.") if scene.strip() else ""
        state["draft_signature"] = signature
        st.session_state[f"comparison_prompt_{label}"] = state["prompt"]
    st.session_state.setdefault(f"comparison_prompt_{label}", state["prompt"])

active_assets = {}
preview_ready = {}
columns = st.columns(2, gap="large")
for label, column in zip(("A", "B"), columns):
    state = versions[label]
    current_signature = (scene.strip(), mood, audio_type, duration, styles[label])
    with column:
        with st.container(key=f"comparison_{label}"):
            version_heading(label, styles[label])
            st.caption("Changing shared settings or styles rebuilds the editable draft.")
            prompt = st.text_area(f"Editable prompt {label}", height=210, key=f"comparison_prompt_{label}")
            state["prompt"] = prompt
            if audio_mode == "Saved audio (no credits)":
                upload = st.file_uploader(f"Upload saved soundtrack {label}", type=["mp3", "wav", "m4a", "aac", "ogg"], key=f"saved_audio_{label}")
                if upload is not None:
                    if upload.getvalue():
                        state["saved_audio"] = upload_asset(upload)
                    else:
                        st.error("This upload is empty. Choose a playable audio file.")
                if state["saved_audio"]:
                    st.caption(f"Saved track retained: {state['saved_audio']['filename']}. Upload another file to replace it.")
            else:
                if st.button(f"Generate {label}", key=f"generate_{label}", type="primary",
                             disabled=not scene.strip() or not prompt.strip() or bool(state["generation_id"]) or bool(video_problem)):
                    try:
                        api_key = st.secrets["STABILITY_API_KEY"]
                        with st.spinner(f"Submitting version {label}…"):
                            job_id = start_audio_generation(prompt, duration, api_key)
                        state["generation_id"] = job_id
                        state["pending_request"] = {"prompt": prompt, "style": styles[label], "duration": duration, "signature": current_signature}
                        state["status"], state["error"] = "generating", None
                        st.success(f"Version {label} submitted. The last completed audio is retained.")
                    except (KeyError, FileNotFoundError):
                        state["error"] = "Add STABILITY_API_KEY to .streamlit/secrets.toml."
                    except (StableAudioError, ValueError) as error:
                        state["error"] = str(error)
                        state["status"] = "submission failed"

            # Existing jobs remain checkable in either audio mode.
            if state["generation_id"]:
                st.info(f"Version {label}: {state['status']}. Its generation ID is retained.")
                if st.button(f"Check {label}", key=f"check_{label}"):
                    try:
                        with st.spinner(f"Checking version {label}…"):
                            audio = fetch_audio_result(state["generation_id"], st.secrets["STABILITY_API_KEY"])
                        if audio is None:
                            state["status"], state["error"] = "generating", None
                            st.info("Still generating. Check the same request again later.")
                        else:
                            state["generated_audio"] = {"data": audio, "mime": "audio/mpeg", "extension": ".mp3",
                                                        "filename": f"generated_{label.lower()}.mp3", "source": "Stable Audio",
                                                        "request": state["pending_request"], "generation_id": state["generation_id"]}
                            state["generation_id"], state["pending_request"] = None, None
                            state["status"], state["error"] = "complete", None
                            state["preview_bytes"], state["preview_signature"] = None, None
                            # Refresh disabled Generate buttons without another API call.
                            st.rerun()
                    except (KeyError, FileNotFoundError):
                        state["error"] = "Restore STABILITY_API_KEY, then check this same request again."
                    except (StableAudioError, ValueError) as error:
                        state["error"], state["status"] = str(error), "check failed; request retained"
                with st.expander(f"Trouble retrieving version {label}?"):
                    st.warning("Forgetting only removes local tracking and does not cancel the server job. A new generation may use additional credits.")
                    if st.button(f"Forget pending request {label}", key=f"forget_{label}"):
                        state["generation_id"], state["pending_request"] = None, None
                        state["status"], state["error"] = "request forgotten", None
                        st.rerun()
            if state["error"]:
                st.error(state["error"])

            asset = state["saved_audio"] if audio_mode == "Saved audio (no credits)" else state["generated_audio"]
            active_assets[label] = asset
            identity = (video_id, digest(asset["data"]) if asset else None, duration)
            if state["preview_signature"] != identity:
                state["preview_bytes"], state["preview_signature"] = None, None
            preview_ready[label] = False
            if asset:
                if asset["mime"]:
                    st.audio(asset["data"], format=asset["mime"])
                else:
                    st.info("This older saved track has no format metadata. Re-upload it to restore playback.")
                st.caption(f"Current soundtrack source: {asset['source']}.")
                request = asset.get("request")
                if request:
                    st.caption(f"Completed track style: {request['style']} · requested length: {request['duration']} seconds.")
                    if request["signature"] != current_signature or request["prompt"] != prompt:
                        st.warning("This completed track belongs to an earlier request, there is no new audio.")
                if state["generation_id"] and audio_mode == "Generate with Stable Audio":
                    st.caption("Playing the previous completed track while the new request is pending.")
                st.download_button(f"Download Version {label} audio", data=asset["data"],
                                   file_name=f"scenesound_version_{label.lower()}{asset['extension']}",
                                   mime=asset["mime"] or "application/octet-stream", key=f"download_audio_{label}")
                if st.button(f"Build preview {label}", key=f"preview_{label}", disabled=not video_bytes or bool(video_problem)):
                    try:
                        with st.spinner(f"Building preview {label}…"):
                            state["preview_bytes"] = create_preview(video_bytes, asset["data"], duration)
                        state["preview_signature"] = identity
                    except PreviewError as error:
                        state["preview_bytes"], state["preview_signature"] = None, None
                        st.error(str(error))
                preview_ready[label] = bool(state["preview_bytes"]) and state["preview_signature"] == identity
                if preview_ready[label]:
                    st.video(state["preview_bytes"])
                    st.download_button(f"Download Version {label} MP4", data=state["preview_bytes"],
                                       file_name=f"scenesound_version_{label.lower()}.mp4", mime="video/mp4", key=f"download_preview_{label}")

with st.container(key="comparison_choice"):
    section("03 / SELECT & EXPORT", "Choose your soundtrack",
            "Watch both previews, choose the better fit, and download your selection.",
            "comparison-choice")
    pair_identity = (video_id, duration, *(digest(active_assets[label]["data"]) if active_assets[label] else None for label in ("A", "B")))
    if st.session_state.get("comparison_pair_identity") != pair_identity:
        st.session_state["comparison_preference"] = None
        st.session_state["comparison_pair_identity"] = pair_identity
    both_ready = all(preview_ready.values())
    # Migrate the earlier "No preference" option without selecting a new answer.
    if st.session_state.get("comparison_preference") not in (None, "A", "B", "Neither"):
        st.session_state["comparison_preference"] = None
    preference = st.radio("Which soundtrack works better?", ["A", "B", "Neither"],
                          format_func=lambda choice: f"Version {choice}" if choice in ("A", "B") else choice,
                          index=None, horizontal=True, disabled=not both_ready, key="comparison_preference")

    # Feedback belongs to this audio/video pair and this particular choice.
    # Keep it during downloads and ordinary reruns; clear it for a different choice.
    feedback_identity = (pair_identity, preference) if both_ready else None
    if st.session_state.get("comparison_feedback_identity") != feedback_identity:
        st.session_state["comparison_feedback"] = []
        st.session_state["comparison_feedback_identity"] = feedback_identity

    if not both_ready:
        st.caption("Build both current video previews before choosing a preference.")
    elif preference in ("A", "B", "Neither"):
        if preference == "Neither":
            st.info("Neither soundtrack fits yet. Try editing the prompts or choosing different styles above. "
                    "Then generate or upload new audio and rebuild the previews to compare again.")
        else:
            st.success(f"You selected Version {preference} for this scene.")

        st.multiselect("What influenced your choice? (optional)",
                       ["Mood fit", "Instrumentation", "Pacing", "Audio quality"],
                       key="comparison_feedback")
        st.caption("Feedback stays in this session; it is not submitted or saved to a database.")

        if preference in ("A", "B"):
            selected_asset = active_assets[preference]
            audio_download, video_download = st.columns(2)
            with audio_download:
                st.download_button("Download selected audio", data=selected_asset["data"],
                                   file_name=f"scenesound_selected_{preference.lower()}{selected_asset['extension']}",
                                   mime=selected_asset["mime"] or "application/octet-stream",
                                   key="download_selected_audio")
            with video_download:
                st.download_button("Download selected video preview", data=versions[preference]["preview_bytes"],
                                   file_name=f"scenesound_selected_{preference.lower()}.mp4",
                                   mime="video/mp4", key="download_selected_preview", type="primary")
    else:
        st.caption("Watch both versions, then choose Version A, Version B, or Neither.")

footer(REPO_ROOT)
