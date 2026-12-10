"""Describe footage and review a local prompt before visiting generation."""
from html import escape

import streamlit as st

from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.prompts import build_prompt
from studio_state import inputs, change_field, set_prompt, set_video, clear_video
from ui.components import hero, features, example_demo, about


def render(project, root, pages):
    pid = project["id"]
    state = inputs(st.session_state, pid)
    hero(paged=True)
    left, right = st.columns([1.35, 1], gap="medium")

    def changed(field, key):
        change_field(st.session_state, pid, field, st.session_state[key])

    with left.container(key="controls"):
        st.html('<h2 id="scene-direction">Set the scene</h2>')
        st.caption("Describe what you want to hear, then review the prompt below.")
        key = "_studio_scene"
        st.session_state[key] = state["scene"]
        st.text_area("Scene description", key=key, on_change=changed, args=("scene", key),
                     help="The written description drives the audio; the video is for previewing.")
        mood_col, type_col = st.columns(2)
        for field, label, options, column in (
            ("mood", "Mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent"], mood_col),
            ("audio_type", "Audio type", ["Ambience", "Sound effect", "Instrumental music"], type_col),
        ):
            key = f"_studio_{field}"
            st.session_state[key] = state[field]
            column.selectbox(label, options, key=key, on_change=changed, args=(field, key))
        key = "_studio_duration"
        st.session_state[key] = state["duration"]
        st.slider("Audio duration (seconds)", 5, 20, key=key, on_change=changed, args=("duration", key))
        try:
            records = load_sound_descriptions(root / "data/sound_descriptions.csv")
        except (OSError, ValueError) as error:
            st.error(f"Could not load sound references: {error}")
            return
        actions = st.container(horizontal=True, key="direction_actions")
        if actions.button("Find sound ideas"):
            state["chosen_ids"] = []
            set_prompt(st.session_state, pid, None)
            try:
                st.session_state["matches"] = retrieve_examples(state["scene"], records, state["audio_type"])
            except ValueError as error:
                st.error(str(error))
        matches = st.session_state.get("matches", [])
        lookup = {row["id"]: row for row in matches}
        if matches:
            rows = "".join(f"<tr><td>{escape(r['description'])}</td><td>{r['score']:.3f}</td></tr>" for r in matches)
            st.html('<table class="ideas"><thead><tr><th>Description</th><th>Similarity</th></tr></thead>'
                    f'<tbody>{rows}</tbody></table>')
            key = "_studio_reference_ids"
            st.session_state[key] = [i for i in state["chosen_ids"] if i in lookup]

            def selected_references(widget_key=key):
                state["chosen_ids"] = list(st.session_state[widget_key])
                set_prompt(st.session_state, pid, None)

            st.multiselect("Keep only ideas that fit your scene (optional)", list(lookup),
                           format_func=lambda i: lookup[i]["description"], key=key, on_change=selected_references)
            st.caption("Similarity measures vocabulary overlap, not confidence.")
        elif "matches" in st.session_state:
            st.info("No matching references found. You can still build a prompt.")
        if actions.button("Build & edit prompt", type="primary"):
            try:
                prompt = build_prompt(state["scene"], state["mood"], state["audio_type"], state["duration"],
                                      [lookup[i] for i in state["chosen_ids"] if i in lookup])
                set_prompt(st.session_state, pid, prompt)
            except ValueError as error:
                st.error(str(error))
        st.caption("Retrieving references and building a prompt use no generation credits.")

    with right.container(key="monitor"):
        st.subheader("Your footage")
        upload_key = f"_studio_video_{pid}_{state['upload_revision']}"

        def uploaded():
            clip = st.session_state.get(upload_key)
            set_video(st.session_state, pid, clip.getvalue() if clip else None, clip.name if clip else None)

        st.file_uploader("Upload a short video (MP4)", type=["mp4"], key=upload_key, on_change=uploaded)
        if state["video"]:
            st.caption(f"Using: {state['video_name']}. This footage stays available on the other pages.")
            info = st.session_state.get("uploaded_video_probe") or {}
            if info.get("error"):
                st.warning("Check the video warning in the sidebar before building a preview.")
            elif info.get("duration"):
                st.caption(f"Clip length: {info['duration']:.1f} seconds.")
            st.video(state["video"])
            if st.button("Remove footage"):
                clear_video(st.session_state, pid)
                st.rerun()
        else:
            st.image(str(root / "static/feature-filmstrip.jpg"))
            st.caption("Video is optional. You can generate and edit audio on its own.")
        st.caption("Audio follows your description; the video is not automatically analyzed.")

    with st.container(key="prompt_panel"):
        st.subheader("Review your prompt")
        if state["prompt"] is None:
            st.info("Choose Build & edit prompt to prepare your soundtrack request.")
        else:
            key = "_studio_prompt_editor"
            st.session_state[key] = state["prompt"]

            def edited(widget_key=key):
                set_prompt(st.session_state, pid, st.session_state[widget_key])

            st.text_area("Review and edit your prompt", key=key, height=200, on_change=edited)
            st.caption("Your reviewed prompt stays available on Generate & preview. Rebuilding replaces your edits.")
            st.download_button("Download prompt", state["prompt"], file_name="scenesound_prompt.txt", mime="text/plain")
    st.page_link(pages["generate"], label="Continue to Generate & preview →")
    with st.expander("Examples and about SceneSound"):
        features()
        example_demo(root)
        about()
