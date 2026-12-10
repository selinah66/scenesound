"""Offline tests for Member 1 prompting, validation, iteration, and lineage handoff."""

import unittest
from unittest.mock import patch

from comparison_state import remember_version, workspace
from mvp.iteration import (
    build_iteration_report,
    build_revised_prompt,
    create_version_record,
    merge_preferences,
    summarize_feedback,
)
from mvp.mood import mood_direction, suggest_mood_from_scene, suggest_point
from mvp.prompts import (
    MAX_PROMPT_LENGTH,
    analyze_scene_direction,
    build_prompt,
    resolve_mood_text,
    validate_prompt,
)
from mvp.refinement import QUICK_SUGGESTIONS, interpret_conversational_feedback


class MoodAndPromptingTests(unittest.TestCase):
    def test_tfidf_mood_suggestion_and_direction(self):
        point = suggest_point("rainy alley lone figure uneasy suspense")
        self.assertEqual(len(point), 2)
        self.assertLess(point[0], 0)
        direction = mood_direction(point[0], point[1])
        self.assertIn("Emotional tone", direction)
        suggestion = suggest_mood_from_scene("peaceful calm lake gentle breeze")
        self.assertEqual(suggestion["preset"], "Calm")

    def test_build_prompt_backward_compatible_and_enhanced(self):
        base = build_prompt(
            "Rainy alley at night without vocals.",
            "Tense",
            "Ambience",
            10,
            [{"id": "1", "description": "Steady rain on asphalt"}],
        )
        self.assertIn("Scene: Rainy alley at night without vocals.", base)
        self.assertIn("Intended mood: Tense.", base)
        self.assertIn("Explicit exclusions: vocals.", base)

        enhanced = build_prompt(
            "Rainy alley at night without vocals.",
            "Custom",
            "Ambience",
            12,
            [],
            custom_mood="eerie and hollow",
            intensity=2,
            enhancement_notes="Keep rain steady and close",
        )
        self.assertIn("Intended mood: eerie and hollow.", enhanced)
        self.assertIn("Performance & texture: Dense, close and turbulent.", enhanced)
        self.assertIn("Clarification & focus: Keep rain steady and close", enhanced)
        self.assertEqual(resolve_mood_text("Custom", "bittersweet"), "bittersweet")

    def test_clarification_detects_brief_scene_and_conflict(self):
        brief = analyze_scene_direction("Rain", "Ambience")
        self.assertTrue(any("brief" in c.lower() for c in brief["clarifications"]))

        conflict = analyze_scene_direction("Quiet forest, no music", "Instrumental music")
        self.assertTrue(any("conflicts" in c.lower() for c in conflict["clarifications"]))

    def test_prompt_validation_constraints(self):
        self.assertFalse(validate_prompt("   ", 10)["valid"])
        self.assertFalse(validate_prompt("Valid prompt text here", 3)["valid"])
        self.assertFalse(validate_prompt("Valid prompt text here", 25)["valid"])
        self.assertFalse(validate_prompt("x" * (MAX_PROMPT_LENGTH + 1), 10)["valid"])

        short_warn = validate_prompt("Rain only.", 10)
        self.assertTrue(short_warn["valid"])
        self.assertTrue(short_warn["warnings"])


class IterationAndLineageTests(unittest.TestCase):
    def test_conversational_feedback_and_cumulative_preferences(self):
        base_prompt = build_prompt("Rainy alley at night.", "Tense", "Ambience", 10, [])
        with patch("mvp.audio.start_audio_generation") as mock_submit:
            round1 = interpret_conversational_feedback(
                "Keep the rain but remove distant sirens and make it softer",
                base_prompt,
                target_duration=10,
            )
            mock_submit.assert_not_called()

        self.assertEqual(round1["interpreter_mode"], "rule_based")
        self.assertIn("rain", round1["merged_preferences"]["keeps"][0].lower())
        self.assertIn("distant sirens", round1["merged_preferences"]["excludes"][0].lower())
        self.assertEqual(round1["merged_preferences"]["intensity"], "Softer and more subtle")

        # Round 2 retains round 1 constraints unless overridden.
        round2 = interpret_conversational_feedback(
            "Make it more immersive and brighter",
            round1["revised_prompt"],
            prior_preferences=round1["merged_preferences"],
            target_duration=12,
        )
        self.assertIn("Target duration: 12 seconds.", round2["revised_prompt"])
        self.assertEqual(round2["merged_preferences"]["intensity"], "Softer and more subtle")
        self.assertIn("Add more natural room or outdoor space", round2["merged_preferences"]["tags"])
        self.assertIn("rain", round2["merged_preferences"]["keeps"][0].lower())

        # Conflicting spatial preference overrides the prior one.
        round3 = interpret_conversational_feedback(
            "Make the sound drier and tighter",
            round2["revised_prompt"],
            prior_preferences=round2["merged_preferences"],
            target_duration=12,
        )
        self.assertIn("Make the sound drier and tighter", round3["merged_preferences"]["tags"])
        self.assertNotIn("Add more natural room or outdoor space", round3["merged_preferences"]["tags"])

        # Conflicting exclude drops prior keep.
        merged = merge_preferences(round1["merged_preferences"], {"exclude": "rain"})
        self.assertEqual(merged["keeps"], [])
        self.assertIn("rain", merged["excludes"])
        self.assertTrue(QUICK_SUGGESTIONS)

    def test_restoring_earlier_version_snapshot_avoids_later_preferences(self):
        v1 = create_version_record(
            version=1,
            data=b"mp3-v1",
            prompt="Scene: Rainy alley.\nTarget duration: 10 seconds.",
            duration=10,
            scene="Rainy alley",
            mood="Tense",
            audio_type="Ambience",
            signature=("Rainy alley", "Tense", "Ambience", 10),
            source="generated",
            generation_id="gen_v1",
            preferences_snapshot={"intensity": "Keep as is", "excludes": ["vocals"]},
        )
        v2 = create_version_record(
            version=2,
            data=b"mp3-v2",
            prompt="Scene: Rainy alley.\nTarget duration: 10 seconds.",
            duration=10,
            scene="Rainy alley",
            mood="Tense",
            audio_type="Ambience",
            signature=("Rainy alley", "Tense", "Ambience", 10),
            source="generated",
            generation_id="gen_v2",
            parent_version=1,
            parent_version_id="gen_v1",
            preferences_snapshot={"intensity": "More intense and dramatic", "excludes": ["vocals", "thunder"]},
        )

        # Revising from v1 uses v1's snapshot, not v2's intensity/thunder exclusion.
        from_v1 = interpret_conversational_feedback(
            "Make it warmer",
            v1["prompt"],
            prior_preferences=v1["preferences_snapshot"],
            target_duration=10,
        )
        self.assertEqual(from_v1["merged_preferences"]["intensity"], "Keep as is")
        self.assertEqual(from_v1["merged_preferences"]["excludes"], ["vocals"])
        self.assertIn("Revised from v1", build_iteration_report([v1, v2]))
        self.assertIn("Softer", summarize_feedback({"intensity": "Softer and more subtle"}))

    def test_comparison_and_generation_handoff_lineage(self):
        record = create_version_record(
            version=2,
            data=b"mp3-bytes",
            prompt=build_revised_prompt(
                "Scene: Rainy alley.\nTarget duration: 10 seconds.",
                {"change": "Softer rain"},
            ),
            duration=10,
            scene="Rainy alley",
            mood="Tense",
            audio_type="Ambience",
            signature=("Rainy alley", "Tense", "Ambience", 10),
            source="generated",
            generation_id="gen_2",
            parent_version=1,
            parent_version_id="gen_1",
        )
        session = {}
        state = workspace(session, "proj_1")
        vid = remember_version(state, record)
        self.assertEqual(state["versions"][vid]["parent_version_id"], "gen_1")

        # Simulate project switch / logout clearing session state.
        session.clear()
        new_state = workspace(session, "proj_2")
        self.assertEqual(new_state["versions"], {})


if __name__ == "__main__":
    unittest.main()
