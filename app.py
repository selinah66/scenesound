"""Run using: python -m streamlit run app.py"""

import streamlit as st
from pathlib import Path
from html import escape
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.prompts import build_prompt
from mvp.audio import (
    StableAudioError,
    start_audio_generation,
    fetch_audio_result,)

from editing_workspace import show_sound_workspace
from ui.components import intro, hero, about, features, example_demo, closing, load_styles
from firebase_ui import require_workspace
from media_ui import save_audio_button, show_saved_media
from video_preview_ui import inspect_uploaded_video, show_video_preview
from comparison_ui import remember_completed, show_comparison

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="SceneSound · Sound studio", page_icon="🎬", layout="wide")
load_styles(ROOT)
intro()
hero()
project = require_workspace()
workspace_key = project["id"]
st.subheader(f"Project: {project['title']}")
st.caption("Use Save to project to keep audio and video previews. Other unsaved work stays in this session.")
direction_column, preview_column = st.columns([1.35, 1], gap="medium")
controls = direction_column.container(key="controls")
monitor = preview_column.container(key="monitor")


def section(title, anchor):
    st.html(f'<h3 id="{anchor}">{title}</h3>')


with monitor:
    section("Video preview", "picture")
    st.caption("Optional: add your footage to preview it with a soundtrack.")
    video = st.file_uploader("Upload a short video (MP4)", type=["mp4"], key=f"{workspace_key}_video")
    video_bytes = video.getvalue() if video is not None else None
    video_info = inspect_uploaded_video(video_bytes)
    if video is not None:
        st.video(video)
        st.caption("Original clip. Load sample audio or generate a soundtrack, then build its preview below.")
    else:
        st.image(str(ROOT / "static/feature-filmstrip.jpg"))
        st.caption("Your video will appear here. You can also try the example below.")
    st.caption("Audio is based on your written description. This MVP does not analyze the video.")

with controls:
    section("1. Describe your scene", "scene-direction")
    scene = st.text_area(
        "Scene description",
        key=f"{workspace_key}_scene",
        value="A rainy city alley at night with distant traffic.",
        help="Describe what happens and the sounds you imagine. For example: rain on pavement with distant traffic.",
    )
    mood_field, type_field = st.columns(2)
    mood = mood_field.selectbox("Mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"], key=f"{workspace_key}_mood")
    audio_type = type_field.selectbox(
        "Audio type", ["Ambience", "Sound effect", "Instrumental music"],
        key=f"{workspace_key}_audio_type",
    )
    duration = st.slider("Audio duration (seconds)", 5, 20, 10, key=f"{workspace_key}_duration")
    st.caption("Find sound ideas for optional references, or build a prompt directly. Neither step generates audio.")

    # Reset retrieval and prompt inputs.
    signature = (scene, mood, audio_type, duration)
    if st.session_state.get("input_signature") != signature:
        for key in ("matches", "chosen_ids", "prompt_draft"):
            st.session_state.pop(key, None)
        st.session_state["input_signature"] = signature

    data_path = Path(__file__).resolve().parent / "data" / "sound_descriptions.csv"
    try:
        records = load_sound_descriptions(data_path)
    except (OSError, ValueError) as error:
        st.error(f"Could not load the sound references: {error}")
        st.stop()

    actions = st.container(horizontal=True, key="direction_actions")
    if actions.button("Find sound ideas"):
        st.session_state.pop("chosen_ids", None)
        st.session_state.pop("prompt_draft", None)
        try:
            with st.spinner("Finding sound ideas for your scene…"):
                st.session_state["matches"] = retrieve_examples(scene, records, audio_type)
        except ValueError as error:
            st.error("Add a short scene description first, such as rain on a city street.", icon="❗")

    matches = st.session_state.get("matches", [])
    chosen = []
    if "matches" in st.session_state:
        if matches:
            st.write("Suggested text references")
            rows = "".join(
                f"<tr><td>{escape(row['description'])}</td><td>{row['score']:.3f}</td></tr>"
                for row in matches
            )
            st.html(f'<table class="ideas" aria-label="Suggested text references"><thead>'
                    '<tr><th scope="col">Description</th><th scope="col">Similarity</th></tr>'
                    f'</thead><tbody>{rows}</tbody></table>')
            lookup = {row["id"]: row for row in matches}
            ids = st.multiselect(
                "Keep only ideas that fit your scene (optional)",
                options=list(lookup),
                format_func=lambda sound_id: lookup[sound_id]["description"],
                key="chosen_ids",
                on_change=lambda: st.session_state.pop("prompt_draft", None),
            )
            chosen = [lookup[sound_id] for sound_id in ids]
            st.caption("Similarity is based on vocabulary overlap, not confidence.")
        else:
            st.info("No matching references found. You can still draft from your description.")

    if actions.button("Build & edit prompt", type="secondary" if "prompt_draft" in st.session_state else "primary"):
        try:
            with st.spinner("Building your editable prompt…"):
                st.session_state["prompt_draft"] = build_prompt(
                    scene, mood, audio_type, duration, chosen
                )
        except ValueError as error:
            st.error("Add a short scene description first, such as rain on a city street.", icon="❗")


with st.container(key="prompt_panel"):
    section("2. Review your prompt", "sound-prompt-editor")
    if "prompt_draft" in st.session_state:
        st.caption("Edit the draft before generating. Rebuilding it replaces your edits.")
        prompt = st.text_area("Review and edit your prompt", key="prompt_draft", height=200)
        st.download_button(
            "Download prompt", data=prompt,
            file_name="scenesound_prompt.txt", mime="text/plain",
        )
    else:
        st.caption("Complete the scene settings above, then choose Build & edit prompt.")

def show_preview(video, audio, source, request=None):
    show_video_preview(
        video_bytes, audio, project, source, video_info=video_info, request=request,
    )


with st.container(key="soundtrack_panel"):
    section("3. Generate & preview", "soundtrack")
    st.caption("Generate uses your configured Stability API credits. Samples and local video previews do not submit a new generation.")
    if "prompt_draft" in st.session_state:
        # Preserve the existing job until it has been retrieved.
        pending = "stable_audio_generation_id" in st.session_state
        if st.button(
            "Generate audio", type="primary",
            disabled=pending or not prompt.strip(),
        ):
            try:
                api_key = st.secrets["STABILITY_API_KEY"]
                with st.spinner("Sending your prompt to Stable Audio…"):
                    generation_id = start_audio_generation(
                        prompt=prompt, duration=duration, api_key=api_key,
                    )
                st.session_state["stable_audio_generation_id"] = generation_id
                # Save what was actually submitted, not what inputs say later.
                st.session_state["audio_request"] = {
                    "prompt": prompt,
                    "duration": duration,
                    "signature": signature,
                }
                # Keep the previous completed audio while this request runs.
                st.success("Request sent. Click Check generation status to see when your audio is ready.", icon="✅")
            except (FileNotFoundError, KeyError):
                st.error("Audio generation is not set up yet. Try sample audio below to explore playback and video preview.")
                with st.expander("Generation setup for the team"):
                    st.write("Add STABILITY_API_KEY in Streamlit Secrets or .streamlit/secrets.toml, then try Generate audio again.")
            except (StableAudioError, ValueError) as error:
                st.error(str(error), icon="❗")

    # Outside prompt condition, a job can still be checked after the user changes the scene or clears/rebuilds the prompt.
    if "stable_audio_generation_id" in st.session_state:
        st.info("Your audio request is pending. Check its status below; your last completed audio stays available.")

        if st.button("Check generation status"):
            try:
                api_key = st.secrets["STABILITY_API_KEY"]
                job_id = st.session_state["stable_audio_generation_id"]
                with st.spinner("Checking whether your audio is ready…"):
                    audio_bytes = fetch_audio_result(job_id, api_key)

                if audio_bytes is None:
                    st.info("Still generating. Wait a moment, then click Check generation status again. This checks the same request.")
                else:
                    if st.session_state.get("audio_result"):
                        remember_completed(project, st.session_state["audio_result"])
                    st.session_state["audio_result"] = {
                        **st.session_state.get("audio_request", {}),
                        "data": audio_bytes,
                        "filename": "scenesound_generated.mp3",
                        "mime": "audio/mpeg",
                        "source": "generated",
                        "generation_id": job_id,
                    }
                    remember_completed(project, st.session_state["audio_result"])
                    st.session_state.pop("stable_audio_generation_id", None)
                    st.session_state.pop("audio_request", None)
                    # Refresh the Generate button's disabled state.
                    st.rerun()
            except (FileNotFoundError, KeyError):
                st.error("The API key is unavailable. Ask the team to restore it in Streamlit Secrets, then check this same request again.")
            except (StableAudioError, ValueError) as error:
                # Keep both the job ID and the last completed audio on an error.
                st.error(str(error), icon="❗")

        with st.expander("Trouble retrieving this request?"):
            st.warning(
                "If this request is no longer retrievable, you can forget it. "
                "This does not cancel generation on Stability's servers. "
                "A new generation may use additional credits."
            )

            if st.button("Forget pending request"):
                st.session_state.pop("stable_audio_generation_id", None)
                st.session_state.pop("audio_request", None)
                st.rerun()
    if "audio_result" not in st.session_state:
        st.caption("Your generated audio will appear here. To explore without an API key, try the bundled sample.")
    # Keep this player visible even when no prompt draft is present.
    if "audio_result" in st.session_state:
        result = st.session_state["audio_result"]
        st.subheader("Last completed audio")

        if result.get("source") == "generated":
            st.caption("Generated with Stable Audio.")
        else:
            # A result left over from an older app version may lack metadata.
            st.caption("Previously saved audio; source details are unavailable.")

        if "duration" in result:
            st.caption(f"Requested length: {result['duration']} seconds.")

        if "signature" not in result or "prompt" not in result:
            st.info("The original request details are unavailable for this saved result.")
        elif (
            result["signature"] != signature
            or result["prompt"] != st.session_state.get("prompt_draft")
        ):
            st.info(
                "This audio belongs to an earlier request. Generate again when "
                "you are ready to update it."
            )

        st.audio(result["data"], format=result["mime"])
        st.download_button(
            "Download audio", data=result["data"],
            file_name=result["filename"], mime=result["mime"],
        )

        save_audio_button(project, result, key="save_generated_audio")
        show_preview(video, result["data"], "generated", request=result)

    # Test audio uses a separate state key so it cannot replace generated audio.
    if st.button("Try sample audio (no API call)"):
        audio_path = Path(__file__).resolve().parent / "data" / "test_audio.mp3"
        try:
            test_bytes = audio_path.read_bytes()
            if not test_bytes:
                raise ValueError("The test MP3 is empty. Please use a playable MP3.")
            st.session_state["test_audio_result"] = test_bytes
        except OSError:
            st.error("The sample audio couldn’t be loaded. Ask the team to restore data/test_audio.mp3.")
        except ValueError as error:
            st.error(str(error), icon="❗")

    if "test_audio_result" in st.session_state:
        st.subheader("Sample audio — not a new generation")
        st.audio(st.session_state["test_audio_result"], format="audio/mpeg")
        st.download_button(
            "Download sample audio", data=st.session_state["test_audio_result"],
            file_name="scenesound_test.mp3", mime="audio/mpeg",
        )
        save_audio_button(
            project,
            {"data": st.session_state["test_audio_result"], "filename": "scenesound_test.mp3",
             "mime": "audio/mpeg", "source": "sample"},
            key="save_sample_audio", label="Save sample audio to project",
        )

        show_preview(video, st.session_state["test_audio_result"], "test")

show_saved_media(project)

with st.container(key="editing_workspace_panel"):
    section("4. Edit soundtrack", "edit-soundtrack")
    generated = st.session_state.get("audio_result")
    completed = [generated, *reversed(st.session_state.get("audio_versions", []))]
    if sample := st.session_state.get("test_audio_result"):
        completed.append({
            "data": sample, "name": "Sample soundtrack", "filename": "sample.mp3", "mime": "audio/mpeg",
        })
    show_sound_workspace(
        project, completed=completed, video=video_bytes, video_info=video_info,
        video_name=video.name if video else None, opened=st.session_state.get("opened_saved_media"),
    )
show_comparison(project, video_bytes)

features()
example_demo(ROOT)
about()
closing()
