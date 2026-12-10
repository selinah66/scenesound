"""Isolated offline Streamlit AppTest verification for Member 1 features in app.py."""

from contextlib import ExitStack
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


def _fake_snapshot(job_dict=None, update_time="t0"):
    snap = MagicMock()
    snap.to_dict.return_value = job_dict or {}
    snap.update_time = update_time
    return snap


def _base_patches(project, job_state):
    """Context manager patching auth, Firestore, Storage, and Stability calls offline."""
    stack = ExitStack()
    session_dict = {"uid": "user_1", "email": "cici@example.com"}

    def fake_require_workspace():
        import streamlit as st
        st.session_state.setdefault("firebase_session", session_dict)
        return project

    def fake_read_job(session, project_id):
        return _fake_snapshot(job_state.get("job"), job_state.get("update_time", "t0"))

    submit_mock = MagicMock()
    check_mock = MagicMock(return_value=None)

    stack.enter_context(patch("firebase_ui.require_workspace", side_effect=fake_require_workspace))
    stack.enter_context(patch("mvp.generation_jobs.read_job", side_effect=fake_read_job))
    stack.enter_context(patch("mvp.generation_jobs.submit", submit_mock))
    stack.enter_context(patch("mvp.generation_jobs.check", check_mock))
    stack.enter_context(patch("mvp.generation_usage.user_allowance", return_value={"used": 0, "limit": 4}))
    stack.enter_context(patch("generation_ui._api_key", return_value="fake-test-key"))
    stack.enter_context(patch("media_ui.list_media", return_value=[]))
    stack.enter_context(patch("comparison_ui.list_media", return_value=[]))
    stack.enter_context(patch("editing_workspace.show_sound_workspace", return_value=None))
    return stack, submit_mock, check_mock


def _button_by_label(at, label):
    return next(b for b in at.button if b.label == label)


def test_prompting_mood_enhancement_clarification_and_validation():
    project = {"id": "proj_1", "title": "Rainy Alley"}
    job_state = {"job": {}}
    stack, submit_mock, _ = _base_patches(project, job_state)

    with stack:
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        assert not at.exception

        # 1. TF-IDF mood suggestion
        at.button(key="proj_1_suggest_mood").click().run()
        assert not at.exception
        assert "proj_1_mood_suggestion" in at.session_state
        assert any("Suggested mood:" in c.value for c in at.caption)

        # Custom mood input + Intensity + Enhancement notes
        at.selectbox(key="proj_1_mood").set_value("Custom").run()
        at.text_input(key="proj_1_custom_mood").set_value("eerie and hollow").run()
        at.selectbox(key="proj_1_intensity").set_value(2).run()
        at.text_input(key="proj_1_enhancement_notes").set_value("Keep rain steady").run()

        # 2. Build & edit prompt
        _button_by_label(at, "Build & edit prompt").click().run()
        assert not at.exception
        draft = at.session_state["prompt_draft"]
        assert "Intended mood: eerie and hollow." in draft
        assert "Performance & texture: Dense, close and turbulent." in draft
        assert "Clarification & focus: Keep rain steady" in draft

        # Editable prompt persists manual edit
        at.text_area(key="prompt_draft").set_value(draft + "\nExtra manual detail.").run()
        assert "Extra manual detail." in at.session_state["prompt_draft"]

        # 3. Validation disables Generate audio for invalid inputs
        at.text_area(key="prompt_draft").set_value("   ").run()
        gen_btn = next(b for b in at.button if b.label == "Generate audio")
        assert gen_btn.disabled is True
        assert any("non-empty generation prompt" in e.value for e in at.error)

        at.text_area(key="prompt_draft").set_value("x" * 10001).run()
        gen_btn = next(b for b in at.button if b.label == "Generate audio")
        assert gen_btn.disabled is True
        assert any("10000" in e.value for e in at.error)

        # Short prompt produces warning but allows generation
        at.text_area(key="prompt_draft").set_value("Short rain.").run()
        gen_btn = next(b for b in at.button if b.label == "Generate audio")
        assert gen_btn.disabled is False
        assert any("very short" in w.value for w in at.warning)

        submit_mock.assert_not_called()


def test_conversational_iteration_cumulative_preferences_snapshot_restore_and_handoff():
    project = {"id": "proj_1", "title": "Rainy Alley"}
    job_state = {"job": {}}
    stack, submit_mock, _ = _base_patches(project, job_state)

    with stack:
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        _button_by_label(at, "Build & edit prompt").click().run()

        # Seed v1 completed generation result (as if check() completed)
        at.session_state["audio_result"] = {
            "prompt": at.session_state["prompt_draft"],
            "duration": 10,
            "signature": ("A rainy city alley at night with distant traffic.", "Tense", "Ambience", 10),
            "generation_id": "gen_v1",
            "data": b"ID3-fake-mp3-v1",
            "filename": "scenesound_generated.mp3",
            "mime": "audio/mpeg",
            "source": "generated",
        }
        at.run()
        assert not at.exception
        assert len(at.session_state["audio_versions"]) == 1
        assert at.session_state["audio_versions"][0]["version_id"] == "gen_v1"

        # 4. Quick suggestion populates conversational feedback without generating
        at.button(key="proj_1_quick_0").click().run()
        assert at.session_state["proj_1_conv_feedback"] == "More realistic"
        submit_mock.assert_not_called()

        # 5. Conversational feedback drafts revised prompt without submitting generation
        at.text_input(key="proj_1_conv_feedback").set_value(
            "Keep the rain but remove distant sirens and make it softer"
        ).run()
        at.button(key="proj_1_draft_revision").click().run()
        assert not at.exception
        submit_mock.assert_not_called()

        revised_v2_prompt = at.session_state["prompt_draft"]
        assert "Revision guidance from playback feedback:" in revised_v2_prompt
        assert at.session_state["active_parent_version_id"] == "gen_v1"
        assert at.session_state["retained_preferences"]["intensity"] == "Softer and more subtle"

        # 8. Explicit Generate audio passes prompt, duration, feedback, and parent_version_id
        _button_by_label(at, "Generate audio").click().run()
        assert not at.exception
        submit_mock.assert_called_once()
        call_args = submit_mock.call_args
        assert call_args.args[3] == revised_v2_prompt
        assert call_args.args[4] == 10
        assert call_args.kwargs["parent_version_id"] == "gen_v1"
        assert "Softer and more subtle" in call_args.kwargs["feedback"]

        # Simulate v2 completing
        at.session_state["audio_result"] = {
            "prompt": revised_v2_prompt,
            "duration": 10,
            "signature": ("A rainy city alley at night with distant traffic.", "Tense", "Ambience", 10),
            "generation_id": "gen_v2",
            "parent_version_id": "gen_v1",
            "data": b"ID3-fake-mp3-v2",
            "filename": "scenesound_generated.mp3",
            "mime": "audio/mpeg",
            "source": "generated",
        }
        at.run()
        assert len(at.session_state["audio_versions"]) == 2

        # 6. Cumulative preference retention in round 2 (from v2)
        at.text_input(key="proj_1_conv_feedback").set_value("Make it more immersive and brighter").run()
        at.button(key="proj_1_draft_revision").click().run()
        prefs_after_v2 = at.session_state["retained_preferences"]
        assert prefs_after_v2["intensity"] == "Softer and more subtle"
        assert "Add more natural room or outdoor space" in prefs_after_v2["tags"]

        # 7. Restoring earlier version (v1) restores v1's empty preference snapshot, not v2's
        v1_record = at.session_state["audio_versions"][0]
        at.selectbox(key="proj_1_revision_parent").set_value(v1_record).run()
        assert at.session_state["retained_preferences"] == {}

        # 9. Comparison workspace has both v1 and v2 with parent_version_id on v2
        comp_versions = at.session_state["comparison_workspace"]["versions"]
        assert len(comp_versions) == 2
        v2_comp = next(v for v in comp_versions.values() if v.get("generation_id") == "gen_v2")
        assert v2_comp["parent_version_id"] == "gen_v1"


def test_project_switch_clears_session_refinement_state():
    import firebase_ui

    project_one = {"id": "proj_1", "title": "Project One"}
    job_state = {"job": {}}
    stack, _, _ = _base_patches(project_one, job_state)

    with stack:
        at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        at.session_state["audio_versions"] = [{"version": 1, "data": b"abc", "filename": "v1.mp3", "mime": "audio/mpeg"}]
        at.session_state["retained_preferences"] = {"intensity": "Softer and more subtle"}
        at.session_state["active_parent_version_id"] = "gen_v1"

        # Simulate firebase_ui._switch_project behavior on st.session_state
        fake_session = {"uid": "user_1"}
        with patch.object(firebase_ui, "st") as mock_st, patch.object(
            firebase_ui, "get_project", return_value={"id": "proj_2", "title": "Project Two"}
        ):
            mock_st.session_state = {
                "firebase_session": fake_session,
                "firebase_user_id": "user_1",
                "audio_versions": at.session_state["audio_versions"],
                "retained_preferences": at.session_state["retained_preferences"],
                "active_parent_version_id": at.session_state["active_parent_version_id"],
            }
            firebase_ui._activate_project("proj_2")
            assert "audio_versions" not in mock_st.session_state
            assert "retained_preferences" not in mock_st.session_state
            assert "active_parent_version_id" not in mock_st.session_state
            assert mock_st.session_state["active_project_id"] == "proj_2"

    # Reopening proj_1 in a fresh session starts with session-scoped refinement state empty
    stack2, _, _ = _base_patches(project_one, job_state)
    with stack2:
        at2 = AppTest.from_file(APP_PATH, default_timeout=30).run()
        assert not at2.exception
        assert "audio_versions" not in at2.session_state
        assert "retained_preferences" not in at2.session_state
        assert "active_parent_version_id" not in at2.session_state
