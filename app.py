"""Run with: streamlit run prototypes/comparison/app.py from the repo root."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mvp.audio import StableAudioError, fetch_audio_result, start_audio_generation
from mvp.prompts import build_prompt
from prototypes.comparison.preview import PreviewError, create_preview


st.set_page_config(page_title="SceneSound A/B comparison", page_icon="🎬", layout="wide")
st.title("SceneSound · Soundtrack comparison")
st.caption("Keep the scene, mood, and duration fixed. Compare two musical styles on the same clip.")


def blank_version() -> dict:
    return {
        "generation_id": None,
        "status": "not started",
        "submitted_prompt": None,
        "submitted_style": None,
        "audio_bytes": None,
        "audio_source": None,
        "preview_bytes": None,
        "preview_video_id": None,
        "error": None,
        "draft_signature": None,
        "prompt": "",
    }


versions = st.session_state.setdefault(
    "comparison_versions", {"A": blank_version(), "B": blank_version()}
)

with st.container(border=True):
    st.subheader("Shared settings")
    video = st.file_uploader(
        "Upload one short video", type=["mp4", "mov", "m4v"], key="comparison_video"
    )
    scene = st.text_area(
        "Scene description",
        value="A rainy nighttime alley with distant traffic",
        key="comparison_scene",
    )
    shared_left, shared_right = st.columns(2)
    with shared_left:
        mood = st.selectbox(
            "Intended mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"],
            key="comparison_mood",
        )
        audio_type = st.selectbox(
            "Audio type", ["Instrumental music", "Ambience", "Sound effect"],
            key="comparison_audio_type",
        )
    with shared_right:
        duration = st.slider("Target duration (seconds)", 5, 30, 10, key="comparison_duration")
        audio_mode = st.radio(
            "Audio source", ["Saved audio (no credits)", "Generate with Stable Audio"],
            horizontal=True, key="comparison_audio_mode",
        )

styles_by_type = {
    "Instrumental music": [
        "Sparse piano with low repeating notes",
        "Sustained low strings with restrained percussion",
        "Soft pulsing synth with distant piano",
        "Muted orchestral brass with slow swells",
    ],
    "Ambience": [
        "Steady rain with distant city traffic",
        "Close rain drops, hollow alley echoes, and low wind",
        "Sparse water drips over a quiet urban hum",
        "Heavy rain with occasional distant thunder",
    ],
    "Sound effect": [
        "A single metal door creak followed by a soft slam",
        "Distant footsteps approaching across wet pavement",
        "A passing car splashing through a puddle",
        "A brief gust of wind rattling a loose sign",
    ],
}
style_options = styles_by_type[audio_type]
style_cols = st.columns(2)
styles: dict[str, str] = {}
with style_cols[0]:
    st.subheader("Version A")
    styles["A"] = st.selectbox("Style A", style_options, index=0, key="style_a")
with style_cols[1]:
    st.subheader("Version B")
    styles["B"] = st.selectbox("Style B", style_options, index=1, key="style_b")

video_bytes = video.getvalue() if video is not None else None
video_id = hashlib.sha256(video_bytes).hexdigest() if video_bytes else None
if st.session_state.get("comparison_video_id") != video_id:
    for version in versions.values():
        version["preview_bytes"] = None
        version["preview_video_id"] = None
    st.session_state["comparison_video_id"] = video_id
if video_bytes:
    st.video(video_bytes)
    st.caption("The source video's original audio is excluded from both previews.")

for label in ("A", "B"):
    state = versions[label]
    signature = (scene.strip(), mood, audio_type, duration, styles[label])
    if state["draft_signature"] != signature:
        if scene.strip():
            base = build_prompt(scene, mood, audio_type, duration, [])
            state["prompt"] = f"{base}\nMusical / sound style: {styles[label]}."
        else:
            state["prompt"] = "Enter a scene description to draft this prompt."
        state["draft_signature"] = signature
        st.session_state[f"comparison_prompt_{label}"] = state["prompt"]

columns = st.columns(2, gap="large")
for label, column in zip(("A", "B"), columns):
    state = versions[label]
    with column:
        st.markdown(f"### Version {label}")
        st.caption(f"Selected style: {styles[label]}")
        prompt = st.text_area(
            f"Editable prompt {label}", value=state["prompt"], height=210,
            key=f"comparison_prompt_{label}",
        )
        state["prompt"] = prompt

        if audio_mode == "Saved audio (no credits)":
            saved_audio = st.file_uploader(
                f"Upload saved soundtrack {label}",
                type=["mp3", "wav", "m4a", "aac", "ogg"],
                key=f"saved_audio_{label}",
            )
            if saved_audio is not None:
                new_audio = saved_audio.getvalue()
                audio_id = hashlib.sha256(new_audio).hexdigest()
                if audio_id != state.get("saved_audio_id"):
                    state["audio_bytes"] = new_audio
                    state["saved_audio_id"] = audio_id
                    state["audio_source"] = "saved upload"
                    state["preview_bytes"] = None
                    state["preview_video_id"] = None
                    state["status"] = "saved audio ready"
        else:
            generate_col, check_col = st.columns(2)
            with generate_col:
                if st.button(
                    f"Generate {label}", key=f"generate_{label}",
                    disabled=not prompt.strip() or bool(state["generation_id"]),
                ):
                    try:
                        api_key = st.secrets["STABILITY_API_KEY"]
                        job_id = start_audio_generation(prompt, duration, api_key)
                        state["generation_id"] = job_id
                        state["submitted_prompt"] = prompt
                        state["submitted_style"] = styles[label]
                        state["status"] = "generating"
                        state["error"] = None
                        st.success(f"Version {label} generation submitted. Its status is tracked independently.")
                    except (KeyError, FileNotFoundError):
                        st.error("Add STABILITY_API_KEY to .streamlit/secrets.toml.")
                    except (StableAudioError, ValueError) as error:
                        state["error"] = str(error)
                        state["status"] = "failed"
                        st.error(f"Version {label}: {error}")
            with check_col:
                if st.button(
                    f"Check {label}", key=f"check_{label}",
                    disabled=not state["generation_id"],
                ):
                    try:
                        api_key = st.secrets["STABILITY_API_KEY"]
                        audio = fetch_audio_result(state["generation_id"], api_key)
                        if audio is None:
                            state["status"] = "generating"
                            st.info(f"Version {label} is still generating. Check again later.")
                        else:
                            state["audio_bytes"] = audio
                            state["audio_source"] = "Stable Audio"
                            state["generation_id"] = None
                            state["status"] = "complete"
                            state["error"] = None
                            st.success(f"Version {label} audio is ready.")
                    except (KeyError, FileNotFoundError):
                        st.error("Add STABILITY_API_KEY to .streamlit/secrets.toml.")
                    except (StableAudioError, ValueError) as error:
                        state["error"] = str(error)
                        state["status"] = "failed"
                        st.error(f"Version {label}: {error}")

        if state["generation_id"]:
            st.info(f"Status: {state['status']} · ID retained for the next check")
        elif state["status"]:
            st.caption(f"Status: {state['status']}")
        if state["error"]:
            st.error(state["error"])

        if state["audio_bytes"]:
            st.audio(state["audio_bytes"], format="audio/mpeg")
            st.caption(
                f"Current soundtrack source: {state['audio_source']}. "
                + (f"Submitted style: {state['submitted_style']}." if state["submitted_style"] else "")
            )
            if st.button(f"Build preview {label}", key=f"preview_{label}", disabled=not video_bytes):
                try:
                    state["preview_bytes"] = create_preview(video_bytes, state["audio_bytes"], duration)
                    state["preview_video_id"] = video_id
                    st.success(f"Version {label} preview is ready.")
                except PreviewError as error:
                    state["preview_bytes"] = None
                    state["preview_video_id"] = None
                    st.error(str(error))
            if state["preview_bytes"] and state["preview_video_id"] == video_id:
                st.video(state["preview_bytes"])
                st.download_button(
                    f"Download Version {label} MP4",
                    data=state["preview_bytes"],
                    file_name=f"scenesound_version_{label.lower()}.mp4",
                    mime="video/mp4", key=f"download_preview_{label}",
                )
                st.download_button(
                    f"Download Version {label} audio",
                    data=state["audio_bytes"],
                    file_name=f"scenesound_version_{label.lower()}.mp3",
                    mime="audio/mpeg", key=f"download_audio_{label}",
                )
        elif audio_mode == "Generate with Stable Audio" and state["submitted_prompt"]:
            st.caption("Previous submitted prompt: " + state["submitted_prompt"][:240])

st.divider()
st.subheader("Choose your preferred version")
preference = st.radio(
    "Which soundtrack fits the footage best?", ["A", "B", "No preference"],
    horizontal=True, key="comparison_preference",
)
if preference in ("A", "B"):
    preferred = versions[preference]
    if preferred["preview_bytes"] and preferred["preview_video_id"] == video_id:
        st.download_button(
            f"Download preferred Version {preference}",
            data=preferred["preview_bytes"],
            file_name=f"scenesound_preferred_{preference.lower()}.mp4",
            mime="video/mp4", key="download_preferred",
        )
    else:
        st.info(f"Build the Version {preference} preview before downloading your preferred version.")
else:
    st.caption("No preference recorded. You can still download either completed preview above.")
