"""Offline tests for Prototype 2 iteration helpers and Streamlit UI demo flow."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from mvp.iteration import (
    MAX_PROMPT_LENGTH,
    REVISION_HEADER,
    build_iteration_report,
    build_revised_prompt,
    create_version_record,
    has_actionable_feedback,
    merge_preferences,
    summarize_feedback,
)
from mvp.prompts import build_prompt
from mvp.refinement import interpret_feedback_rule_based, interpret_feedback_with_llm
from mvp.safeguards import get_quota_snapshot, record_live_generation
from mvp.studio_player import build_studio_player_html
from mvp.video_utils import MAX_INLINE_PREVIEW_BYTES, detect_video_mime, inspect_video_bytes


class IterationHelperTests(unittest.TestCase):
    def test_has_actionable_feedback_rejects_default_only_inputs(self):
        self.assertFalse(
            has_actionable_feedback(
                {
                    "rating": 3,
                    "intensity": "Keep as is",
                    "pacing": "Keep as is",
                    "tone": "Keep as is",
                    "tags": [],
                    "keep": "   ",
                    "change": "",
                    "exclude": "",
                }
            )
        )

    def test_build_revised_prompt_applies_feedback_and_updates_duration(self):
        base = build_prompt(
            "A rainy city alley at night.",
            "Tense",
            "Ambience",
            10,
            [{"description": "Steady rain on wet pavement."}],
        )
        revised = build_revised_prompt(
            base,
            {
                "rating": 2,
                "intensity": "More intense and dramatic",
                "pacing": "Keep as is",
                "tone": "Darker, warmer, and lower-pitched",
                "tags": ["Bring foreground sounds closer"],
                "keep": "Steady rain texture",
                "change": "Make footsteps sharper and push traffic further back",
                "exclude": "Sirens",
            },
            target_duration=15,
        )
        self.assertIn("Target duration: 15 seconds.", revised)
        self.assertNotIn("Target duration: 10 seconds.", revised)
        self.assertIn(REVISION_HEADER, revised)
        self.assertIn("Preserve from previous version: Steady rain texture", revised)
        self.assertIn("make intensity more intense and dramatic", revised)
        self.assertIn("Bring foreground sounds closer", revised)
        self.assertIn("Make footsteps sharper", revised)
        self.assertIn("Avoid or remove: Sirens", revised)

    def test_multi_round_revision_replaces_prior_guidance_cleanly(self):
        base = build_prompt("Forest wind at dusk.", "Calm", "Ambience", 10, [])
        round1 = build_revised_prompt(
            base,
            {"intensity": "More intense and dramatic", "change": "Louder wind gusts"},
        )
        round2 = build_revised_prompt(
            round1,
            {"intensity": "Softer and more subtle", "change": "Gentle breeze only"},
        )
        self.assertEqual(round2.count(REVISION_HEADER), 1)
        self.assertNotIn("more intense and dramatic", round2)
        self.assertNotIn("Louder wind gusts", round2)
        self.assertIn("softer and more subtle", round2)
        self.assertIn("Gentle breeze only", round2)

    def test_build_revised_prompt_validates_empty_prompt_and_length(self):
        with self.assertRaises(ValueError):
            build_revised_prompt("   ", {"change": "Louder"})

        with self.assertRaises(ValueError):
            build_revised_prompt("x" * MAX_PROMPT_LENGTH, {"change": "Louder"})

    def test_version_record_and_iteration_report(self):
        v1 = create_version_record(
            version=1,
            data=b"ID3-v1",
            prompt="Initial prompt",
            duration=10,
            scene="Rainy alley",
            mood="Tense",
            audio_type="Ambience",
            signature=("Rainy alley", "Tense", "Ambience", 10),
            source="demo",
        )
        v1["feedback_given"] = {"rating": 3, "change": "Sharper footsteps"}
        v2 = create_version_record(
            version=2,
            data=b"ID3-v2",
            prompt="Revised prompt",
            duration=10,
            scene="Rainy alley",
            mood="Tense",
            audio_type="Ambience",
            signature=("Rainy alley", "Tense", "Ambience", 10),
            source="generated",
            generation_id="a" * 64,
            parent_version=1,
            feedback_from_parent=v1["feedback_given"],
        )
        report = build_iteration_report([v1, v2], preferred_version=2)
        self.assertIn("Selected preferred version:** v2", report)
        self.assertIn("Version 1 (Initial draft)", report)
        self.assertIn("Version 2 (Revised from v1)", report)
        self.assertIn("Sharper footsteps", report)
        self.assertIn("Fit 3/5", summarize_feedback(v1["feedback_given"]))

    def test_merge_preferences_resolves_conflicts_across_rounds(self):
        round1 = merge_preferences(
            None,
            {
                "intensity": "More intense and dramatic",
                "tags": ["Add more natural room or outdoor space"],
                "keep": "steady rain and sirens",
                "change": "Louder wind",
            },
        )
        round2 = merge_preferences(
            round1,
            {
                "intensity": "Softer and more subtle",
                "tags": ["Make the sound drier and tighter"],
                "exclude": "sirens",
                "change": "Cleaner footsteps",
            },
        )
        self.assertEqual(round2["intensity"], "Softer and more subtle")
        self.assertIn("Make the sound drier and tighter", round2["tags"])
        self.assertNotIn("Add more natural room or outdoor space", round2["tags"])
        self.assertEqual(round2["keeps"], [])
        self.assertIn("sirens", round2["excludes"])

    def test_rule_based_interpreter_and_llm_fallback(self):
        rb = interpret_feedback_rule_based(
            "Keep the steady rain but remove sirens and make it softer and sparser",
            "Create a cohesive environmental soundscape.\nScene: Rainy alley\nTarget duration: 10 seconds.",
        )
        self.assertEqual(rb["interpreter_mode"], "rule_based")
        self.assertEqual(rb["structured_feedback"]["intensity"], "Softer and more subtle")
        self.assertEqual(rb["structured_feedback"]["pacing"], "Slower and sparser")
        self.assertIn("steady rain", rb["structured_feedback"]["keep"])
        self.assertIn("sirens", rb["structured_feedback"]["exclude"])

        disabled = interpret_feedback_with_llm(
            "More dramatic",
            "Create a cohesive environmental soundscape.\nScene: Rainy alley",
            api_key="",
            enabled=False,
        )
        self.assertEqual(disabled["interpreter_mode"], "rule_based")
        self.assertTrue(disabled["fallback_reason"])

        with patch("google.genai.Client", side_effect=RuntimeError("API unreachable")):
            errored = interpret_feedback_with_llm(
                "More dramatic",
                "Create a cohesive environmental soundscape.\nScene: Rainy alley",
                api_key="dummy-key",
                enabled=True,
            )
        self.assertEqual(errored["interpreter_mode"], "rule_based")
        self.assertIn("fell back", errored["fallback_reason"].lower())


class StreamlitDemoFlowTests(unittest.TestCase):
    def test_end_to_end_offline_demo_iteration_without_api_calls(self):
        """Test initial generation and conversational refinement flow in Offline Demo mode."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        self.assertFalse(at.exception)

        # Offline Demo is the default (index 0); sidebar radio should already be set.
        self.assertEqual(at.session_state.get("generation_mode", "Offline Demo"), "Offline Demo")

        # Generate initial soundtrack in Offline Demo mode — the generate button is key="gen_initial"
        gen_btn = at.button(key="gen_initial")
        gen_btn.click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(len(at.session_state.get("audio_versions", [])), 1)

        # Submit a conversational refinement instruction via key="refinement_instruction"
        at.text_area(key="refinement_instruction").set_value(
            "Make rain softer and emphasize footsteps"
        ).run(timeout=15)
        self.assertFalse(at.exception)

        # Click Interpret changes — key="interpret_btn"
        at.button(key="interpret_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertIn("pending_refinement", at.session_state)
        pr = at.session_state["pending_refinement"]
        self.assertIn("Make rain softer and emphasize footsteps", pr["revised_prompt"])
        self.assertEqual(pr["interpreter_mode"], "rule_based")

        # Click Generate refined — key="gen_refine_btn"
        at.button(key="gen_refine_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(len(at.session_state.get("audio_versions", [])), 2)
        v2 = at.session_state["audio_versions"][1]
        self.assertEqual(v2["parent_version"], 1)
        self.assertEqual(v2["source"], "demo")

    def test_pending_live_job_with_existing_audio_renders_poll_check_once(self):
        """Regression test: pending v2+ job must not raise duplicate poll_check key error."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        self.assertFalse(at.exception)

        # Create v1 via Offline Demo (no API calls).
        at.button(key="gen_initial").click().run(timeout=15)
        self.assertFalse(at.exception)

        # Simulate a pending live job while audio_versions already has v1.
        at.session_state["stable_audio_job_id"] = "a" * 64
        at.run(timeout=15)
        self.assertFalse(at.exception)

        poll_buttons = [btn for btn in at.button if btn.key == "poll_check"]
        self.assertEqual(len(poll_buttons), 1)

    def test_chat_history_escapes_html_markup(self):
        """Regression test: user and assistant chat bubbles must escape HTML markup."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        self.assertFalse(at.exception)

        at.button(key="gen_initial").click().run(timeout=15)
        self.assertFalse(at.exception)

        malicious = "Make rain softer <script>alert('xss')</script>"
        at.text_area(key="refinement_instruction").set_value(malicious).run(timeout=15)
        at.button(key="interpret_btn").click().run(timeout=15)
        self.assertFalse(at.exception)

        chat_bubbles = [
            md.value
            for md in at.markdown
            if '<div class="ss-chat-user">' in md.value or '<div class="ss-chat-ai">' in md.value
        ]
        self.assertEqual(len(chat_bubbles), 2)
        for bubble in chat_bubbles:
            self.assertNotIn("<script>", bubble)
            self.assertIn("&lt;script&gt;", bubble)

    def test_quick_suggestions_and_revised_prompt_update_across_rounds(self):
        """Regression test: quick suggestions and revised prompt editor update on repeat interactions."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        at.button(key="gen_initial").click().run(timeout=15)
        self.assertFalse(at.exception)

        # First quick suggestion click (after initial text_area render)
        at.button(key="qs_0").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(at.text_area(key="refinement_instruction").value, "More realistic")
        at.button(key="interpret_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        first_revised = at.text_area(key="revised_prompt_edit").value
        self.assertIn("More realistic", first_revised)

        # Second quick suggestion click & re-interpret without generating yet
        at.button(key="qs_2").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(at.text_area(key="refinement_instruction").value, "Less intense")
        at.button(key="interpret_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        second_revised = at.text_area(key="revised_prompt_edit").value
        self.assertIn("Less intense", second_revised)
        self.assertIn("softer and more subtle", second_revised)

    def test_structured_feedback_merges_preferences_and_version_restore_rolls_back(self):
        """Regression test: structured feedback retains prefs and restoring v1 rolls back prefs + parent."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        at.button(key="gen_initial").click().run(timeout=15)
        self.assertFalse(at.exception)

        # Round 1 via structured feedback: should merge into cumulative_prefs
        at.selectbox(key="int_v1").set_value("More intense and dramatic").run(timeout=15)
        at.text_input(key="keep_v1").set_value("steady rain").run(timeout=15)
        at.button(key="apply_struct").click().run(timeout=15)
        self.assertFalse(at.exception)
        prefs_after_struct = at.session_state["cumulative_prefs"]
        self.assertEqual(prefs_after_struct["intensity"], "More intense and dramatic")
        self.assertIn("steady rain", prefs_after_struct["keeps"])

        # Generate v2
        at.button(key="gen_refine_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(len(at.session_state["audio_versions"]), 2)
        self.assertEqual(at.session_state["active_version"], 2)

        # Round 2 conversational refinement should retain intensity + steady rain unless overridden
        at.text_area(key="refinement_instruction").set_value("Slower and sparser").run(timeout=15)
        at.button(key="interpret_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        prefs_round2 = at.session_state["cumulative_prefs"]
        self.assertEqual(prefs_round2["intensity"], "More intense and dramatic")
        self.assertEqual(prefs_round2["pacing"], "Slower and sparser")
        self.assertIn("steady rain", prefs_round2["keeps"])
        self.assertIn("pending_refinement", at.session_state)

        # One-click restore back to v1 should restore v1's empty preferences_snapshot and clear stale draft
        at.button(key="ver_btn_1").click().run(timeout=15)
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["active_version"], 1)
        self.assertEqual(at.session_state["cumulative_prefs"], {})
        self.assertNotIn("pending_refinement", at.session_state)

        # Subsequent refinement after restoring v1 should use v1 as parent_version
        at.text_area(key="refinement_instruction").set_value("Brighter and crisper").run(timeout=15)
        at.button(key="interpret_btn").click().run(timeout=15)
        at.button(key="gen_refine_btn").click().run(timeout=15)
        self.assertFalse(at.exception)
        v3 = at.session_state["audio_versions"][2]
        self.assertEqual(v3["parent_version"], 1)

    def test_clear_session_resets_ui_and_video_without_touching_global_quota(self):
        """Regression test: Clear session resets versions, video, and feedback but preserves global quota."""
        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "live_usage_quota.json"
            record_live_generation(quota_path=quota_file, now=1000.0)
            before_quota = get_quota_snapshot(quota_file)
            self.assertEqual(before_quota["total_generations"], 1)

            with patch("mvp.safeguards.DEFAULT_QUOTA_PATH", quota_file):
                app_path = str(Path(__file__).resolve().parents[1] / "app.py")
                at = AppTest.from_file(app_path)
                at.run(timeout=15)
                self.assertEqual(at.session_state["generation_mode"], "Offline Demo")

                # Generate v1, set feedback + simulated uploaded video state
                at.button(key="gen_initial").click().run(timeout=15)
                at.session_state["video_bytes"] = b"fake-mov-data"
                at.session_state["video_mime"] = "video/quicktime"
                at.session_state["video_meta"] = {
                    "format": "MOV",
                    "mime_type": "video/quicktime",
                    "inline_sync_supported": True,
                }
                at.text_area(key="refinement_instruction").set_value("More cinematic").run(timeout=15)
                at.button(key="interpret_btn").click().run(timeout=15)
                self.assertFalse(at.exception)

                # Click Clear session
                at.button(key="clear_session").click().run(timeout=15)
                self.assertFalse(at.exception)
                self.assertEqual(at.session_state["audio_versions"], [])
                self.assertNotIn("video_bytes", at.session_state)
                self.assertNotIn("video_mime", at.session_state)
                self.assertNotIn("video_meta", at.session_state)
                self.assertNotIn("chat_history", at.session_state)
                self.assertNotIn("cumulative_prefs", at.session_state)
                self.assertNotIn("pending_refinement", at.session_state)
                self.assertEqual(at.session_state["video_upload_nonce"], 1)

            # Global quota file must remain untouched
            after_quota = get_quota_snapshot(quota_file)
            self.assertEqual(after_quota["total_generations"], 1)

    def test_oversized_video_skips_inline_base64_preview_and_shows_fallback(self):
        """Regression test: >25 MB video is not embedded into studio player and shows fallback note."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)
        at.button(key="gen_initial").click().run(timeout=15)

        oversized = b"x" * (MAX_INLINE_PREVIEW_BYTES + 1)
        at.session_state["video_bytes"] = oversized
        at.session_state["video_mime"] = "video/mp4"
        at.session_state["video_meta"] = {
            "format": "MP4",
            "mime_type": "video/mp4",
            "inline_sync_supported": False,
        }
        at.run(timeout=15)
        self.assertFalse(at.exception)
        captions = [c.value for c in at.caption]
        self.assertTrue(any("25 MB" in c for c in captions))

    def test_full_offline_demo_workflow_with_tfidf_prompt_edit_and_export(self):
        """End-to-end offline workflow: scene -> TF-IDF retrieval -> prompt edit -> v1 -> refine -> export."""
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path)
        at.run(timeout=15)

        at.text_area(key="scene_input").set_value("Rainy city street at night with footsteps").run(timeout=15)
        at.button(key="find_refs").click().run(timeout=15)
        self.assertFalse(at.exception)
        matches = at.session_state["matches"]
        self.assertGreater(len(matches), 0)

        # Select top TF-IDF match and build/edit prompt
        first_ref_key = f"ref_{matches[0]['id']}"
        at.checkbox(key=first_ref_key).set_value(True).run(timeout=15)
        at.button(key="build_prompt_btn").click().run(timeout=15)
        self.assertIn("prompt_draft", at.session_state)
        edited_prompt = at.session_state["prompt_draft"] + "\nCustom note: crisp pavement."
        at.text_area(key="_prompt_draft_edit").set_value(edited_prompt).run(timeout=15)

        at.button(key="gen_initial").click().run(timeout=15)
        self.assertFalse(at.exception)
        v1 = at.session_state["audio_versions"][0]
        self.assertIn("Custom note: crisp pavement.", v1["prompt"])
        self.assertEqual(v1["source"], "demo")

        report = build_iteration_report(at.session_state["audio_versions"], preferred_version=1)
        self.assertIn("Version 1 (Initial draft)", report)
        self.assertIn("Custom note: crisp pavement.", report)


class VideoAndPlayerTests(unittest.TestCase):
    def test_detect_video_mime_and_inline_size_limit(self):
        self.assertEqual(detect_video_mime("clip.mp4"), "video/mp4")
        self.assertEqual(detect_video_mime("clip.MOV"), "video/quicktime")
        self.assertEqual(detect_video_mime("clip.m4v"), "video/x-m4v")
        self.assertEqual(detect_video_mime("clip.webm", "video/webm"), "video/webm")

        small_meta = inspect_video_bytes("scene.mov", b"0" * 1024)
        self.assertEqual(small_meta["mime_type"], "video/quicktime")
        self.assertTrue(small_meta["inline_sync_supported"])

        large_meta = inspect_video_bytes("scene.mp4", b"0" * (MAX_INLINE_PREVIEW_BYTES + 1))
        self.assertFalse(large_meta["inline_sync_supported"])

    def test_studio_player_html_uses_video_mime_and_mobile_safe_css(self):
        html_with_mov, height_vid = build_studio_player_html(
            audio_bytes=b"ID3-audio",
            version=1,
            source_label="Demo",
            video_bytes=b"mov-bytes",
            video_mime="video/quicktime",
        )
        self.assertIn("video/quicktime", html_with_mov)
        self.assertIn("overflow-x: hidden", html_with_mov)
        self.assertIn("@media (max-width: 480px)", html_with_mov)
        self.assertGreaterEqual(height_vid, 425)

        html_audio_only, height_aud = build_studio_player_html(
            audio_bytes=b"ID3-audio",
            version=1,
            source_label="Demo",
            video_bytes=None,
        )
        self.assertNotIn("<video ", html_audio_only)
        self.assertGreaterEqual(height_aud, 182)


if __name__ == "__main__":
    unittest.main()
