"""Run from the repository root: python -m streamlit run prototypes/comparison/app.py"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mvp.audio import StableAudioError
from prototypes.comparison.branding import load_styles, header, section, version_heading, footer
from prototypes.comparison.player import render_player
from prototypes.comparison.preview import PreviewError, create_preview, probe_video_metadata
from prototypes.comparison.workflow import (
    CUSTOM_STYLE, STYLES, check_generation, digest, initialize_versions,
    load_demo, prepare_prompt, submit_generation, track_title, upload_asset,
)

st.set_page_config(page_title="SceneSound · Find your scene's soundtrack", page_icon="🎬", layout="wide")
load_styles(REPO_ROOT)
header(REPO_ROOT)
versions = initialize_versions(st.session_state)


def upload_key(base):
    epoch = st.session_state.get("comparison_upload_epoch", 0)
    return f"{base}_{epoch}" if epoch else base


# Both entry actions only change local inputs. They never generate audio.
try_demo, create_own = st.columns(2)
with try_demo:
    if st.button("Try the demo — no credits needed", key="load_comparison_demo", type="primary"):
        try:
            load_demo(st.session_state, versions, Path(__file__).parent / "examples")
        except (OSError, ValueError):
            st.error("The demo files are unavailable. You can upload your own clip and saved soundtracks below.")
with create_own:
    if st.button("Create your own", key="create_own_comparison"):
        st.session_state.pop("comparison_demo_video", None)
        st.session_state["comparison_upload_epoch"] = st.session_state.get("comparison_upload_epoch", 0) + 1
        st.session_state["comparison_audio_mode"] = "Generate with Stable Audio"
st.caption("The demo uses prerecorded results. Loading it replaces saved uploads and keeps your generated tracks and pending requests.")

with st.container(key="comparison_shared"):
    section("01 / YOUR SCENE", "Set the scene", "One clip. One mood. Two ways to tell the story.", "comparison-settings")
    demo_video = st.session_state.get("comparison_demo_video")
    with st.expander("Scene details", expanded=not bool(demo_video)):
        video = st.file_uploader("Add your scene", type=["mp4", "mov", "m4v"], key=upload_key("comparison_video"))
        video_bytes = video.getvalue() if video is not None else demo_video
        if video is None and video_bytes:
            st.caption("Using the saved demo scene. Upload a clip to use your own footage.")
        scene = st.text_area("What happens in the scene?", value="A nighttime city street, with people heading home under warm lights.",
                             key="comparison_scene", help="Describe the setting, action, and sounds you want. Include anything to avoid.")
        mood_col, type_col = st.columns(2)
        with mood_col:
            mood = st.selectbox("How should it feel?", ["Calm", "Tense", "Hopeful", "Mysterious", "Melancholic", "Joyful", "Urgent"], key="comparison_mood")
        with type_col:
            audio_type = st.selectbox("What do you need?", ["Instrumental music", "Ambience", "Sound effect"], key="comparison_audio_type")
    video_id = digest(video_bytes) if video_bytes else None
    probe = st.session_state.get("comparison_video_probe", {})
    if probe.get("id") != video_id or (video_bytes and "has_audio" not in probe):
        probe = {"id": video_id, "duration": None, "has_audio": False, "error": None}
        if video_bytes:
            try:
                with st.spinner("Reading your clip…"):
                    probe.update(probe_video_metadata(video_bytes))
            except PreviewError as error:
                probe["error"] = str(error)
        st.session_state["comparison_video_probe"] = probe
    video_duration, video_problem = probe.get("duration"), probe.get("error")
    if video_duration is not None and video_duration < 1:
        video_problem = "Choose a clip at least one second long."
    if video_problem:
        st.warning(video_problem)
    max_duration = min(30, max(1, math.floor(video_duration))) if video_duration else 30
    duration_key = "comparison_duration"
    if duration_key in st.session_state:
        st.session_state[duration_key] = max(1, min(max_duration, int(st.session_state[duration_key])))
    if max_duration == 1:
        duration = 1
        st.session_state[duration_key] = 1
        st.caption("Preview length: 1 second.")
    else:
        options = {"min_value": 1, "max_value": max_duration, "key": duration_key}
        if duration_key not in st.session_state:
            options["value"] = min(10, max_duration)
        duration = st.slider("Preview length (seconds)", **options)
    if video_duration:
        st.caption(f"Clip: {video_duration:.1f} seconds. Both versions use the same first {duration} seconds.")
    st.caption("Audio follows your written description; the video is not automatically analyzed.")
    audio_mode = st.radio("How would you like to add sound?", ["Saved audio (no credits)", "Generate with Stable Audio"],
                          format_func=lambda value: "Upload saved audio" if value.startswith("Saved") else "Create new soundtracks",
                          horizontal=True, key="comparison_audio_mode")
    if audio_mode == "Generate with Stable Audio":
        st.caption("Each Generate button creates one new soundtrack and uses API credits. Previewing and mixing use existing audio.")

section("02 / SOUND DIRECTIONS", "Shape your alternatives", "Give the same scene two different sound directions.", "comparison-versions")
styles, signatures = {}, {}
columns = st.columns(2, gap="large")
for label, column, initial in zip(("A", "B"), columns, (0, 1)):
    state = versions[label]
    with column:
        with st.container(key=f"comparison_{label}"):
            version_heading(label, "Sound direction" if audio_mode == "Generate with Stable Audio" else "Saved soundtrack")
            if audio_mode == "Generate with Stable Audio":
                options = list(STYLES[audio_type]) + [CUSTOM_STYLE]
                style_key = f"style_{label.lower()}"
                if st.session_state.get(style_key) not in (None, *options):
                    st.session_state[style_key] = options[initial]
                selected = st.selectbox(f"Direction {label}", options, index=initial, key=style_key)
                if selected == CUSTOM_STYLE:
                    direction = st.text_area(f"Describe direction {label}", key=f"comparison_custom_{label}",
                                             placeholder="For example: delicate bells over a soft, warm drone.", height=100)
                    styles[label] = "Custom direction"
                else:
                    styles[label] = selected
                    direction = STYLES[audio_type][selected]
                    st.caption(direction)
            else:
                styles[label], direction = "Saved soundtrack", "Use the uploaded soundtrack."
                upload = st.file_uploader(f"Soundtrack {label}", type=["mp3", "wav", "m4a", "aac", "ogg"], key=upload_key(f"saved_audio_{label}"))
                if upload is not None:
                    if upload.getvalue():
                        state["saved_audio"] = upload_asset(upload)
                    else:
                        st.error("This file is empty. Choose another soundtrack.")
                if state["saved_audio"]:
                    st.caption(state["saved_audio"]["filename"])
                    if state["saved_audio"]["source"] == "bundled demo audio":
                        st.caption("Saved example; changing the description does not change this recording.")
            signature = (scene.strip(), mood, audio_type, duration, direction)
            signatures[label] = signature
            prompt, changed = prepare_prompt(state, st.session_state, label, signature, direction)
            if audio_mode == "Generate with Stable Audio":
                if changed:
                    st.info("Your edited prompt was kept. Review it in Advanced before generating with the new settings.")
                with st.expander("Advanced: edit prompt"):
                    if st.button(f"Rebuild prompt {label} (replace edits)", key=f"rebuild_prompt_{label}", disabled=not scene.strip()):
                        prompt, _ = prepare_prompt(state, st.session_state, label, signature, direction, rebuild=True)
                    prompt = st.text_area(f"Audio prompt {label}", key=f"comparison_prompt_{label}", height=180)
                    state["prompt"] = prompt
                    st.caption("Untouched drafts follow your settings. Your manual edits stay until you rebuild.")
                disabled = not scene.strip() or not prompt.strip() or not direction.strip() or not video_bytes or bool(video_problem) or bool(state["generation_id"])
                if st.button(f"Generate {label}", key=f"generate_{label}", type="primary", disabled=disabled):
                    try:
                        with st.spinner(f"Starting soundtrack {label}…"):
                            submit_generation(state, prompt, duration, st.secrets["STABILITY_API_KEY"], signature, styles[label])
                    except (KeyError, FileNotFoundError):
                        state["error"] = "Generation is not configured. Try the saved demo, or add the Stability API key in Streamlit secrets."
                    except (StableAudioError, ValueError) as error:
                        state["error"] = str(error)
                if state["error"] and not state["generation_id"]:
                    st.error(state["error"])
            asset = state["saved_audio"] if audio_mode == "Saved audio (no credits)" else state["generated_audio"]
            if asset:
                st.caption("Ready: " + track_title(label, asset))
                request = asset.get("request")
                if request and (request.get("signature") != signature or request.get("prompt") != state["prompt"]):
                    st.caption("This is your previous completed soundtrack. New settings do not change it until you generate again.")
            elif not state["generation_id"]:
                st.caption("Add a soundtrack to hear this version.")
            if state["generation_id"]:
                st.info(f"Creating soundtrack {label}. Your previous completed track is kept.")

# Only this small status section refreshes automatically. It never submits a job.
auto_updates = any(state["generation_id"] and not state["poll_paused"] for state in versions.values())
@st.fragment(run_every=3 if auto_updates else None)
def generation_status():
    refresh = False
    for label, state in versions.items():
        if not state["generation_id"]:
            continue
        if not state["poll_paused"]:
            try:
                refresh = check_generation(state, st.secrets["STABILITY_API_KEY"]) or refresh
            except (KeyError, FileNotFoundError):
                state.update(poll_paused=True, error="Restore the Stability API key to check this request.")
                refresh = True
        if state["generation_id"]:
            st.caption(f"Soundtrack {label}: {state['status']}. Status updates do not create another soundtrack.")
            with st.expander(f"Generation help · {label}"):
                if state["error"]:
                    st.warning(state["error"])
                if st.button(f"Check again {label}", key=f"check_{label}"):
                    try:
                        check_generation(state, st.secrets["STABILITY_API_KEY"], restart=True)
                        refresh = True
                    except (KeyError, FileNotFoundError):
                        st.warning("Add your API key to Streamlit secrets, then check this same request.")
                st.caption("Forgetting a request does not cancel it on the server. Generating again may use more credits.")
                if st.button(f"Forget pending request {label}", key=f"forget_{label}"):
                    state.update(generation_id=None, pending_request=None, poll_paused=False, poll_started=None, error=None, status="request forgotten")
                    refresh = True
    if refresh:
        st.rerun()
generation_status()

section("03 / COMPARE & CHOOSE", "Hear the difference", "Switch soundtracks while watching the same moment in your scene.", "comparison-choice")
with st.expander("Sound mix: volume, ending fade, and original audio"):
    volume = st.slider("Soundtrack volume (%)", 0, 100, 80, key="comparison_mix_volume") / 100
    fade_max = min(3.0, float(duration))
    if "comparison_mix_fade" in st.session_state:
        st.session_state["comparison_mix_fade"] = min(fade_max, max(0.0, float(st.session_state["comparison_mix_fade"])))
    fade_options = {"min_value": 0.0, "max_value": fade_max, "step": 0.1, "key": "comparison_mix_fade"}
    if "comparison_mix_fade" not in st.session_state:
        fade_options["value"] = min(0.8, fade_max)
    fade = st.slider("Ending fade (seconds)", **fade_options)
    has_original = bool(probe.get("has_audio"))
    if not has_original:
        st.session_state["comparison_keep_original"] = False
    keep_original = st.checkbox("Keep the clip's original audio", key="comparison_keep_original", disabled=not has_original)
    original_volume = st.slider("Original audio volume (%)", 0, 100, 100, key="comparison_original_volume") / 100 if keep_original else 1.0
    if not has_original:
        st.caption("This clip has no original audio track.")
    st.caption("These settings apply equally to both video previews and exports. They use no generation credits.")
if keep_original:
    st.caption("Original scene audio is kept and mixed with the soundtrack.")
else:
    st.caption("Previews replace the clip's original sound. You can keep it in Sound mix.")

assets, previews, labels, identities = {}, {}, {}, {}
for label, state in versions.items():
    asset = state["saved_audio"] if audio_mode == "Saved audio (no credits)" else state["generated_audio"]
    assets[label] = asset
    identity = (video_id, digest(asset["data"]) if asset else None, duration, volume, fade, keep_original, original_volume)
    identities[label] = identity
    if state["preview_signature"] != identity:
        state["preview_bytes"], state["preview_signature"] = None, None
    can_preview = bool(video_bytes and asset and not video_problem)
    if can_preview and state["preview_attempt"] != identity:
        state["preview_attempt"] = identity
        try:
            with st.spinner(f"Preparing preview {label}…"):
                state["preview_bytes"] = create_preview(video_bytes, asset["data"], duration,
                    soundtrack_volume=volume, fade_out=fade, keep_source_audio=keep_original, source_volume=original_volume)
            state["preview_signature"], state["preview_error"] = identity, None
        except PreviewError as error:
            state["preview_bytes"], state["preview_signature"], state["preview_error"] = None, None, str(error)
    if can_preview and state["preview_attempt"] == identity and state["preview_error"]:
        st.warning(f"Preview {label}: {state['preview_error']}")
        if st.button(f"Retry preview {label}", key=f"retry_preview_{label}"):
            state["preview_attempt"] = None
            st.rerun()
    if state["preview_bytes"] and state["preview_signature"] == identity:
        previews[label], labels[label] = state["preview_bytes"], track_title(label, asset)
if previews:
    render_player(previews, labels)
elif video_bytes and not video_problem:
    st.video(video_bytes, muted=True)
    st.caption("Your scene is ready. Add a soundtrack above to hear it here.")
else:
    st.info("Try the demo, or add a short clip and two soundtracks to start comparing.")

with st.container(key="comparison_choice"):
    pair_identity = tuple(identities[label] for label in ("A", "B"))
    if st.session_state.get("comparison_pair_identity") != pair_identity:
        st.session_state["comparison_preference"] = None
        st.session_state["comparison_pair_identity"] = pair_identity
    if st.session_state.get("comparison_preference") not in (None, "A", "B", "Neither"):
        st.session_state["comparison_preference"] = None
    both_ready = len(previews) == 2
    preference = st.radio("Which soundtrack works better?", ["A", "B", "Neither"], index=None,
                          format_func=lambda value: labels.get(value, f"Version {value}") if value != "Neither" else "Neither fits yet",
                          horizontal=True, disabled=not both_ready, key="comparison_preference")
    if not both_ready:
        st.caption("Add both soundtracks to choose between them. Previews are prepared automatically.")
        if len(previews) == 1:
            available = next(iter(previews))
            st.download_button(f"Download available video · {available}", data=previews[available],
                               file_name=f"scenesound_version_{available.lower()}.mp4", mime="video/mp4",
                               key="download_available_preview")
            asset = assets[available]
            st.download_button(f"Download available audio · {available}", data=asset["data"],
                               file_name=f"scenesound_version_{available.lower()}{asset['extension']}",
                               mime=asset["mime"] or "application/octet-stream", key="download_available_audio")
            st.caption("Audio-only downloads are the original soundtrack; mix settings apply to the video.")
    elif preference in ("A", "B"):
        selected = assets[preference]
        st.success(f"You selected {labels[preference]} for this scene.")
        st.download_button("Download video with this soundtrack", data=previews[preference],
                           file_name=f"scenesound_selected_{preference.lower()}.mp4", mime="video/mp4",
                           key="download_selected_preview", type="primary")
        st.download_button("Download audio only", data=selected["data"],
                           file_name=f"scenesound_selected_{preference.lower()}{selected['extension']}",
                           mime=selected["mime"] or "application/octet-stream", key="download_selected_audio")
        st.caption("Audio-only downloads contain the original soundtrack. Volume, fades, and original scene audio are applied to the video export.")
    elif preference == "Neither":
        st.info("Try a different direction above. You can keep one version and replace the other, then compare again.")
    else:
        st.caption("Watch both alternatives and choose the one that tells your story.")
    feedback_identity = (pair_identity, preference) if both_ready else None
    if st.session_state.get("comparison_feedback_identity") != feedback_identity:
        st.session_state["comparison_feedback"] = []
        st.session_state["comparison_feedback_comment"] = ""
        st.session_state["comparison_feedback_identity"] = feedback_identity
    if both_ready and preference in ("A", "B", "Neither"):
        with st.expander("Optional feedback · this visit only"):
            st.multiselect("What influenced your choice?", ["Mood fit", "Instrumentation", "Pacing", "Audio quality"], key="comparison_feedback")
            st.text_area("Your notes (optional)", key="comparison_feedback_comment", height=100, max_chars=1000)
            st.caption("These notes stay in this session. They are not submitted or used to generate audio.")
footer(REPO_ROOT)
