"""Meaningful integration checks; no live API calls or credits."""
import base64
import copy
import unittest
from unittest.mock import patch

from mvp.audio import StableAudioError
from scene_editor.backend import EditorBackend

REQUEST = dict(prompt="Only soft rain, no footsteps.", scene="A rainy alley.",
               category="Ambience", name="Rain", notes="Behind the action.",
               duration=5, level=1, mood="Uneasy", customMood="nostalgic")
JOB = "a" * 64


class EditorBackendTests(unittest.TestCase):
    @patch("scene_editor.backend.start_audio_generation", return_value=JOB)
    @patch("scene_editor.backend.fetch_audio_result", side_effect=[None, b"MP3 provider bytes"])
    def test_provider_path_retains_request_and_previous_job_until_complete(self, fetch, start):
        backend = EditorBackend()
        request = copy.deepcopy(REQUEST)
        event = dict(id="submit-1", action="generate", track_id="rain", request=request)
        result = backend.handle(event, "test-key")
        self.assertEqual(result["status"], "pending")
        self.assertNotIn("test-key", str(result))
        request["prompt"] = "Later edit"
        self.assertEqual(backend.handle(event, "test-key"), result)
        duplicate_click = {**event, "id": "submit-2"}
        self.assertEqual(backend.handle(duplicate_click, "test-key")["generation_id"], JOB)
        start.assert_called_once_with(REQUEST["prompt"], 5, "test-key")
        pending = backend.handle(dict(id="check-1", action="check", track_id="rain"), "test-key")
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(pending["request"]["prompt"], REQUEST["prompt"])
        done = backend.handle(dict(id="check-2", action="check", track_id="rain"), "test-key")
        self.assertEqual(done["status"], "audio")
        self.assertEqual(base64.b64decode(done["data"]), b"MP3 provider bytes")
        self.assertEqual(done["request"]["prompt"], REQUEST["prompt"])
        self.assertNotIn("rain", backend.jobs)
        self.assertEqual(fetch.call_count, 2)

    @patch("scene_editor.backend.start_audio_generation")
    def test_missing_key_or_invalid_request_never_calls_provider(self, start):
        backend = EditorBackend()
        event = dict(id="missing", action="generate", track_id="rain", request=REQUEST)
        self.assertEqual(backend.handle(event)["status"], "error")
        for i, change in enumerate([{"duration": 21}, {"duration": True},
                                    {"category": "Unknown"}, {"prompt": ""},
                                    {"level": 3}]):
            result = backend.handle({**event, "id": f"invalid-{i}", "request": {**REQUEST, **change}}, "test-key")
            self.assertEqual(result["status"], "error")
        start.assert_not_called()

    @patch("scene_editor.backend.start_audio_generation", return_value=JOB)
    def test_replayed_submit_is_not_retried_after_response_cache_eviction(self, start):
        backend = EditorBackend()
        event = dict(id="original-submit", action="generate", track_id="rain", request=REQUEST)
        backend.handle(event, "key")
        backend.handle(dict(id="forget", action="forget", track_id="rain"), "key")
        for i in range(12):
            backend.handle(dict(id=f"unknown-{i}", action="unknown", track_id="rain"), "key")
        self.assertEqual(backend.handle(event, "key")["status"], "error")
        start.assert_called_once()

    @patch("scene_editor.backend.fetch_audio_result", return_value=b"MP3")
    def test_browser_saved_job_can_be_retrieved_after_server_restart(self, fetch):
        result = EditorBackend().handle(dict(id="recover", action="check", track_id="rain",
            generation_id=JOB, request=REQUEST), "same-key")
        self.assertEqual(result["status"], "audio")
        fetch.assert_called_once_with(JOB, "same-key")

    @patch("scene_editor.backend.start_audio_generation", side_effect=StableAudioError("Connection uncertain; do not automatically resubmit."))
    def test_uncertain_submission_is_not_repeated_by_component_rerun(self, start):
        backend = EditorBackend()
        event = dict(id="uncertain", action="generate", track_id="rain", request=REQUEST)
        for _ in range(3):
            self.assertEqual(backend.handle(event, "key")["status"], "error")
        self.assertEqual(start.call_count, 1)

    def test_original_mood_suggestion_and_no_arbitrary_provider_events(self):
        backend = EditorBackend()
        result = backend.handle(dict(id="mood", action="mood", scene="peaceful calm lake", revision=4))
        self.assertEqual(result["status"], "mood")
        self.assertGreater(result["point"][0], 0)
        self.assertLess(result["point"][1], 0)
        self.assertIsNone(backend.handle({"id": "not/a/valid/id"}))


if __name__ == "__main__":
    unittest.main()
