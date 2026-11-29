"""Run using: python -m streamlit run app.py"""

import streamlit as st
from streamlit.runtime import get_instance
from pathlib import Path
from html import escape
from mvp.preview import build_preview
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.prompts import build_prompt
from mvp.audio import (
    StableAudioError,
    start_audio_generation,
    fetch_audio_result,)

from ui.components import intro, about, features, sample_player, closing

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="SceneSound · Sound studio", page_icon="🎬", layout="wide")
st.markdown("<style>" + (ROOT / "ui/studio.css").read_text() + "</style>", unsafe_allow_html=True)
intro()
about()
controls = st.container(key="controls")
monitor = st.container(key="monitor")
soundtrack = st.container(key="soundtrack_panel")


def section(title, anchor):
    st.html(f'<h3 id="{anchor}">{title}</h3>')


with monitor:
    section("Picture monitor", "picture")
    video = st.file_uploader("Upload scene", type=["mp4"])
    if video is not None:
        st.video(video)
    else:
        st.caption("Awaiting footage")

with controls:
    section("Scene direction", "scene-direction")
    description, settings = st.columns([1.25, 1])
    scene = description.text_area(
        "Scene description",
        value="A rainy city alley at night with distant traffic.",
    )
    mood_field, type_field = settings.columns(2)
    mood = mood_field.selectbox("Mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"])
    audio_type = type_field.selectbox(
        "Audio type", ["Ambience", "Sound effect", "Instrumental music"]
    )
    duration = settings.slider("Duration (seconds)", 5, 20, 10)

    # Reset retrieval and prompt inputs.
    signature = (scene, mood, audio_type, duration)
    if st.session_state.get("input_signature") != signature:
        for key in ("matches", "chosen_ids", "prompt_draft"):
            st.session_state.pop(key, None)
        st.session_state["input_signature"] = signature

    data_path = Path(__file__).resolve().parent / "data" / "sound_descriptions.csv"
    records = load_sound_descriptions(data_path)

    actions = st.container(horizontal=True, key="direction_actions")
    if actions.button("Find sound ideas"):
        st.session_state.pop("chosen_ids", None)
        st.session_state.pop("prompt_draft", None)
        try:
            st.session_state["matches"] = retrieve_examples(scene, records, audio_type)
        except ValueError as error:
            st.error(str(error), icon="❗")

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

    if actions.button("Review sound prompt", type="secondary" if "prompt_draft" in st.session_state else "primary"):
        try:
            st.session_state["prompt_draft"] = build_prompt(
                scene, mood, audio_type, duration, chosen
            )
        except ValueError as error:
            st.error(str(error), icon="❗")

    if "prompt_draft" in st.session_state:
        st.html('<div id="sound-prompt-editor"></div>')
        prompt = st.text_area(
            "Review and edit your prompt",
            key="prompt_draft",
        )
        st.download_button(
            "Download prompt", data=prompt,
            file_name="scenesound_prompt.txt", mime="text/plain",
        )

        # Member 3 & 4: preserve the existing job until it has been retrieved.
        pending = "stable_audio_generation_id" in st.session_state
        if st.button(
            "Generate sound", type="primary",
            disabled=pending or not prompt.strip(),
        ):
            try:
                api_key = st.secrets["STABILITY_API_KEY"]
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
                st.success("Audio generation submitted. Use Check status to retrieve it.", icon="✅")
            except (FileNotFoundError, KeyError):
                st.error("Add STABILITY_API_KEY to .streamlit/secrets.toml.")
            except (StableAudioError, ValueError) as error:
                st.error(str(error), icon="❗")

    # Outside prompt condition, a job can still be checked after the user changes the scene or clears/rebuilds the prompt.
    if "stable_audio_generation_id" in st.session_state:
        st.info("An audio request is pending. Check it before submitting another.")

        if st.button("Check Stable Audio status"):
            try:
                api_key = st.secrets["STABILITY_API_KEY"]
                job_id = st.session_state["stable_audio_generation_id"]
                audio_bytes = fetch_audio_result(job_id, api_key)

                if audio_bytes is None:
                    st.info("Audio is still generating. Check again later.")
                else:
                    st.session_state["audio_result"] = {
                        **st.session_state.get("audio_request", {}),
                        "data": audio_bytes,
                        "filename": "scenesound_generated.mp3",
                        "mime": "audio/mpeg",
                        "source": "generated",
                        "generation_id": job_id,
                    }
                    st.session_state.pop("stable_audio_generation_id", None)
                    st.session_state.pop("audio_request", None)
                    # Refresh the Generate button's disabled state.
                    st.rerun()
            except (FileNotFoundError, KeyError):
                st.error("Add STABILITY_API_KEY to .streamlit/secrets.toml.")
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

def show_preview(video, audio, source, audio_id):
    state_key = f"{source}_preview"
    identity = (video.file_id, audio_id) if video is not None else None
    previous = st.session_state.get(state_key)
    if previous and previous[0] != identity:
        del st.session_state[state_key]
    if video is None:
        st.caption("Upload an MP4 to preview it with this soundtrack.")
        return
    if st.button("Preview with this audio", key=f"build_{source}_preview"):
        try:
            with st.spinner("Preparing video preview…"):
                combined = build_preview(video.getvalue(), audio)
            st.session_state[state_key] = (identity, combined)
        except ValueError as error:
            st.error(str(error), icon="❗")
    if state_key in st.session_state:
        st.video(st.session_state[state_key][1])


with soundtrack:
    section("Soundtrack", "soundtrack")
    # Member 4: this player remains visible even when no prompt draft is present.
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

        show_preview(video, result["data"], "generated", result.get("generation_id") or result["data"])

    # Test audio uses a separate state key so it cannot replace generated audio.
    if st.button("Load test audio (no API call)"):
        audio_path = Path(__file__).resolve().parent / "data" / "test_audio.mp3"
        try:
            test_bytes = audio_path.read_bytes()
            if not test_bytes:
                raise ValueError("The test MP3 is empty. Please use a playable MP3.")
            st.session_state["test_audio_result"] = test_bytes
        except OSError:
            st.error("Could not read data/test_audio.mp3. Check the file and permissions.")
        except ValueError as error:
            st.error(str(error), icon="❗")

    if "test_audio_result" in st.session_state:
        st.subheader("Test audio — not AI-generated")
        st.audio(st.session_state["test_audio_result"], format="audio/mpeg")
        st.download_button(
            "Download test audio", data=st.session_state["test_audio_result"],
            file_name="scenesound_test.mp3", mime="audio/mpeg",
        )

        show_preview(video, st.session_state["test_audio_result"], "test", st.session_state["test_audio_result"])

features()
sample_url = get_instance().media_file_mgr.add(str(ROOT / "data/test_audio.mp3"), "audio/mpeg", "sample-player")
clip_url = (get_instance().media_file_mgr.add(video.getvalue(), "video/mp4", "example-clip")
            if video is not None else None)
references = retrieve_examples(scene, records, audio_type) if scene.strip() else []
draft = st.session_state.get("prompt_draft")
if draft is None:
    draft = build_prompt(scene, mood, audio_type, duration, chosen) if scene.strip() else ""
result = st.session_state.get("audio_result", {})
generated = bool(result.get("source") == "generated" and result.get("signature") == signature
                 and result.get("prompt") == draft)
if generated:
    sample_url = get_instance().media_file_mgr.add(result["data"], result["mime"], "example-result")
sample_player(
    sample_url, scene, references, generated,
    mood=mood, audio_type=audio_type, duration=duration,
    has_draft="prompt_draft" in st.session_state,
    clip_url=clip_url, clip_name=video.name if video else "",
)
closing()
