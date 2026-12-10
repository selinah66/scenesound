"""Run using: python -m streamlit run app.py"""

import streamlit as st
from pathlib import Path
from html import escape
from hashlib import sha256
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.mood import suggest_mood_from_scene
from mvp.prompts import (
    INTENSITY_LEVELS,
    analyze_scene_direction,
    build_prompt,
    resolve_mood_text,
    validate_prompt,
)
from mvp.iteration import (
    INTENSITY_OPTIONS,
    PACING_OPTIONS,
    REFINEMENT_TAGS,
    TONE_OPTIONS,
    build_iteration_report,
    build_revised_prompt,
    create_version_record,
    has_actionable_feedback,
    merge_preferences,
    summarize_feedback,
)
from mvp.refinement import QUICK_SUGGESTIONS, interpret_conversational_feedback
from generation_ui import generation_controls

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
st.caption("Generation progress and completed soundtracks are saved in this project. Built previews are cached in this project. Use Save to project to keep a sample soundtrack.")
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
    mood = mood_field.selectbox("Mood", ["Tense", "Calm", "Melancholic", "Joyful", "Urgent", "Custom"], key=f"{workspace_key}_mood")
    custom_mood = ""
    if mood == "Custom":
        custom_mood = mood_field.text_input(
            "Custom mood",
            key=f"{workspace_key}_custom_mood",
            placeholder="e.g. bittersweet, eerie, hopeful",
        )
    effective_mood = resolve_mood_text(mood, custom_mood)
    audio_type = type_field.selectbox(
        "Audio type", ["Ambience", "Sound effect", "Instrumental music"],
        key=f"{workspace_key}_audio_type",
    )
    if st.button("Suggest mood from scene", key=f"{workspace_key}_suggest_mood"):
        suggestion = suggest_mood_from_scene(scene)
        st.session_state[f"{workspace_key}_mood_suggestion"] = suggestion
    if mood_hint := st.session_state.get(f"{workspace_key}_mood_suggestion"):
        st.caption(f"Suggested mood: **{mood_hint['preset']}** · {mood_hint['direction']}")

    intensity_field, duration_field = st.columns([1, 1.4])
    intensity = intensity_field.selectbox(
        "Intensity",
        options=[0, 1, 2],
        index=1,
        format_func=lambda lvl: INTENSITY_LEVELS[lvl],
        key=f"{workspace_key}_intensity",
    )
    duration = duration_field.slider("Audio duration (seconds)", 5, 20, 10, key=f"{workspace_key}_duration")

    direction_info = analyze_scene_direction(scene, audio_type)
    with st.expander("Prompt enhancement & clarification", expanded=False):
        for note in direction_info["clarifications"]:
            st.caption(f"• {note}")
        if direction_info["exclusions"]:
            st.caption(f"Detected exclusions: {', '.join(direction_info['exclusions'])}")
        enhancement_notes = st.text_input(
            "Additional focus or clarification (optional)",
            key=f"{workspace_key}_enhancement_notes",
            placeholder="e.g. keep rain steady, no sudden thunder, close-mic footsteps",
        )
    st.caption("Find sound ideas for optional references, or build a prompt directly. Neither step generates audio.")

    # Reset retrieval and prompt inputs when scene settings change, unless preserving an active revision.
    signature = (scene, effective_mood, audio_type, duration)
    if st.session_state.get("input_signature") != signature:
        if not st.session_state.pop("_preserving_revision", False):
            for key in ("matches", "chosen_ids", "prompt_draft", "active_parent_version_id",
                        "active_feedback_text", "active_feedback_struct", "retained_preferences"):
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
                    scene,
                    mood,
                    audio_type,
                    duration,
                    chosen,
                    custom_mood=custom_mood,
                    intensity=intensity,
                    enhancement_notes=enhancement_notes,
                )
                for key in ("active_parent_version_id", "active_feedback_text",
                            "active_feedback_struct", "retained_preferences"):
                    st.session_state.pop(key, None)
        except ValueError as error:
            st.error(str(error), icon="❗")


if "_pending_prompt_draft" in st.session_state:
    st.session_state["prompt_draft"] = st.session_state.pop("_pending_prompt_draft")

with st.container(key="prompt_panel"):
    section("2. Review your prompt", "sound-prompt-editor")
    if notice := st.session_state.pop("_revision_notice", None):
        st.success(notice)
    if "prompt_draft" in st.session_state:
        st.caption("Edit the draft before generating. Rebuilding it replaces your edits.")
        prompt = st.text_area("Review and edit your prompt", key="prompt_draft", height=200)
        validation = validate_prompt(prompt, duration)
        for err in validation["errors"]:
            st.error(err)
        for warn in validation["warnings"]:
            st.warning(warn)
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


def remember_for_comparison(result):
    """Register completed results once, including before a controller rerun."""
    if not result or not isinstance(result.get("data"), (bytes, bytearray)):
        return
    identity = (
        project["id"], str(result.get("generation_id") or ""),
        sha256(result["data"]).hexdigest(),
    )
    seen = st.session_state.get("_app_comparison_registered", set())
    if identity not in seen:
        remember_completed(project, result)
        # Mark only after registration succeeds so a failed call can be retried.
        st.session_state["_app_comparison_registered"] = set(seen) | {identity}


def _sync_completed_version(result):
    """Record each completed audio result once in session audio_versions with lineage."""
    if not result or not isinstance(result.get("data"), (bytes, bytearray)):
        return
    identity = (
        project["id"],
        str(result.get("generation_id") or ""),
        sha256(result["data"]).hexdigest(),
    )
    seen = st.session_state.get("_app_versions_recorded", set())
    if identity in seen:
        return

    versions = st.session_state.setdefault("audio_versions", [])
    next_ver = len(versions) + 1
    parent_id = result.get("parent_version_id") or st.session_state.get("active_parent_version_id")
    parent_num = None
    if parent_id:
        for item in versions:
            if parent_id in (item.get("generation_id"), item.get("version_id")):
                parent_num = item.get("version")
                break

    record = create_version_record(
        version=next_ver,
        data=bytes(result["data"]),
        prompt=result.get("prompt") or st.session_state.get("prompt_draft", ""),
        duration=result.get("duration") or duration,
        scene=scene,
        mood=effective_mood,
        audio_type=audio_type,
        signature=tuple(result.get("signature") or signature),
        source=result.get("source") or "generated",
        generation_id=result.get("generation_id"),
        parent_version=parent_num,
        parent_version_id=parent_id,
        feedback_from_parent=st.session_state.get("active_feedback_struct"),
        preferences_snapshot=dict(st.session_state.get("retained_preferences") or {}),
    )
    record["filename"] = result.get("filename") or record["filename"]
    record["version_id"] = result.get("generation_id") or f"v{next_ver}_{sha256(result['data']).hexdigest()[:8]}"
    versions.append(record)
    st.session_state["_app_versions_recorded"] = set(seen) | {identity}
    st.session_state[f"{workspace_key}_pending_revision_parent"] = record


with st.container(key="soundtrack_panel"):
    section("3. Generate & preview", "soundtrack")
    st.caption("Generate uses your configured Stability API credits. Samples and local video previews do not submit a new generation.")
    # Remember the previous result before the controller can replace it/rerun.
    remember_for_comparison(st.session_state.get("audio_result"))
    _sync_completed_version(st.session_state.get("audio_result"))
    generation_controls(
        project,
        st.session_state.get("prompt_draft"),
        duration,
        signature,
        parent_version_id=st.session_state.get("active_parent_version_id"),
        feedback=st.session_state.get("active_feedback_text", ""),
    )
    if "audio_result" not in st.session_state:
        st.caption("Your generated audio will appear here. To explore without an API key, try the bundled sample.")
    # Keep this player visible even when no prompt draft is present.
    if "audio_result" in st.session_state:
        result = st.session_state["audio_result"]
        remember_for_comparison(result)
        _sync_completed_version(result)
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

        st.caption("Saved in this project. Reopen it from Saved project files.")
        show_preview(video, result["data"], "generated", request=result)

        versions = st.session_state.get("audio_versions", [])
        if versions:
            with st.expander("Revise & iterate on a version (drafts prompt only; does not generate)", expanded=False):
                version_options = list(reversed(versions))
                if pending_parent := st.session_state.pop(f"{workspace_key}_pending_revision_parent", None):
                    st.session_state[f"{workspace_key}_revision_parent"] = pending_parent
                selected_parent = st.selectbox(
                    "Base version to revise",
                    options=version_options,
                    format_func=lambda v: (
                        f"v{v['version']} · {v.get('mood') or 'Unspecified'} ({v.get('duration')}s)"
                        + (f" — revised from v{v['parent_version']}" if v.get("parent_version") else "")
                    ),
                    key=f"{workspace_key}_revision_parent",
                )
                parent_stable_id = (
                    selected_parent.get("generation_id")
                    or selected_parent.get("version_id")
                )
                # Restore the selected parent's preference snapshot when switching versions.
                if st.session_state.get("_loaded_revision_parent") != parent_stable_id:
                    st.session_state["_loaded_revision_parent"] = parent_stable_id
                    st.session_state["retained_preferences"] = dict(
                        selected_parent.get("preferences_snapshot") or {}
                    )

                st.caption("Quick refinement ideas:")
                quick_cols = st.columns(3)
                for idx, suggestion_text in enumerate(QUICK_SUGGESTIONS):
                    if quick_cols[idx % 3].button(suggestion_text, key=f"{workspace_key}_quick_{idx}"):
                        st.session_state[f"{workspace_key}_conv_feedback"] = suggestion_text

                conv_message = st.text_input(
                    "Describe what to keep or change",
                    key=f"{workspace_key}_conv_feedback",
                    placeholder="e.g. Keep the rain but remove distant sirens and make it softer",
                )
                if st.button("Draft revised prompt", key=f"{workspace_key}_draft_revision"):
                    try:
                        base_prompt = selected_parent.get("prompt") or st.session_state.get("prompt_draft", "")
                        interpreted = interpret_conversational_feedback(
                            conv_message,
                            base_prompt,
                            prior_preferences=selected_parent.get("preferences_snapshot") or {},
                            target_duration=duration,
                        )
                        st.session_state["_pending_prompt_draft"] = interpreted["revised_prompt"]
                        st.session_state["retained_preferences"] = interpreted["merged_preferences"]
                        st.session_state["active_parent_version_id"] = parent_stable_id
                        st.session_state["active_feedback_struct"] = interpreted["structured_feedback"]
                        st.session_state["active_feedback_text"] = summarize_feedback(interpreted["structured_feedback"])
                        st.session_state["_preserving_revision"] = True
                        st.session_state["_revision_notice"] = interpreted["assistant_summary"]
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))

                with st.expander("Structured feedback controls", expanded=False):
                    s_col1, s_col2, s_col3 = st.columns(3)
                    s_intensity = s_col1.selectbox("Intensity adjustment", INTENSITY_OPTIONS, key=f"{workspace_key}_fb_intensity")
                    s_pacing = s_col2.selectbox("Pacing adjustment", PACING_OPTIONS, key=f"{workspace_key}_fb_pacing")
                    s_tone = s_col3.selectbox("Tone adjustment", TONE_OPTIONS, key=f"{workspace_key}_fb_tone")
                    s_tags = st.multiselect("Refinement focus", REFINEMENT_TAGS, key=f"{workspace_key}_fb_tags")
                    s_keep = st.text_input("Keep from this version", key=f"{workspace_key}_fb_keep")
                    s_change = st.text_input("Specific change", key=f"{workspace_key}_fb_change")
                    s_exclude = st.text_input("Exclude / avoid", key=f"{workspace_key}_fb_exclude")
                    if st.button("Apply structured feedback", key=f"{workspace_key}_apply_struct"):
                        struct_fb = {
                            "intensity": s_intensity,
                            "pacing": s_pacing,
                            "tone": s_tone,
                            "tags": s_tags,
                            "keep": s_keep,
                            "change": s_change,
                            "exclude": s_exclude,
                        }
                        if not has_actionable_feedback(struct_fb):
                            st.warning("Select at least one adjustment or enter keep/change/exclude notes.")
                        else:
                            try:
                                base_prompt = selected_parent.get("prompt") or st.session_state.get("prompt_draft", "")
                                prior_prefs = selected_parent.get("preferences_snapshot") or {}
                                revised = build_revised_prompt(
                                    base_prompt,
                                    struct_fb,
                                    target_duration=duration,
                                    prior_preferences=prior_prefs,
                                )
                                st.session_state["_pending_prompt_draft"] = revised
                                st.session_state["retained_preferences"] = merge_preferences(prior_prefs, struct_fb)
                                st.session_state["active_parent_version_id"] = parent_stable_id
                                st.session_state["active_feedback_struct"] = struct_fb
                                st.session_state["active_feedback_text"] = summarize_feedback(struct_fb)
                                st.session_state["_preserving_revision"] = True
                                st.rerun()
                            except ValueError as error:
                                st.error(str(error))

                st.download_button(
                    "Download iteration log",
                    data=build_iteration_report(versions),
                    file_name="scenesound_iteration_log.md",
                    mime="text/markdown",
                    key=f"{workspace_key}_download_iter_log",
                )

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
