"""Offline metadata round-trip checks. No SDK, credentials or network required."""
from copy import deepcopy
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

from audio_metadata import validate_metadata, version_metadata
from comparison_state import remember_version, workspace

ROOT = Path(__file__).resolve().parents[1]


class BackendError(RuntimeError):
    pass


class AlreadyExists(Exception):
    pass


class PreconditionFailed(Exception):
    pass


def load_module(name, filename, dependencies):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, dependencies):
        spec.loader.exec_module(module)
    return module


def dependencies():
    firebase = types.ModuleType("firebase_admin")
    firebase.firestore = types.SimpleNamespace(SERVER_TIMESTAMP=datetime.now(timezone.utc))
    firebase.storage = types.SimpleNamespace()
    return {
        "firebase_admin": firebase,
        "firebase_backend": types.SimpleNamespace(BackendError=BackendError, _clients=Mock(), get_project=Mock()),
        "google": types.ModuleType("google"),
        "google.cloud": types.ModuleType("google.cloud"),
        "google.cloud.firestore_v1": types.ModuleType("google.cloud.firestore_v1"),
        "google.cloud.firestore_v1.base_query": types.SimpleNamespace(FieldFilter=Mock()),
        "google.api_core": types.ModuleType("google.api_core"),
        "google.api_core.exceptions": types.SimpleNamespace(
            AlreadyExists=AlreadyExists, PreconditionFailed=PreconditionFailed,
            FailedPrecondition=PreconditionFailed, GoogleAPICallError=RuntimeError, NotFound=LookupError),
    }


class Ref:
    def __init__(self):
        self.record = None
        self.fail_update = False

    def get(self, **kwargs):
        return types.SimpleNamespace(to_dict=lambda: deepcopy(self.record))

    def create(self, record, **kwargs):
        if self.record is not None:
            raise AlreadyExists()
        self.record = deepcopy(record)

    def update(self, fields, **kwargs):
        if self.fail_update:
            raise RuntimeError("simulated unavailable write")
        self.record.update(deepcopy(fields))


class Blob:
    def __init__(self):
        self.data = None
        self.generation = 1
        self.uploads = 0
        self.metadata = {}

    def upload_from_string(self, data, **kwargs):
        self.uploads += 1
        if self.data is not None:
            raise PreconditionFailed()
        self.data = bytes(data)
        self.size = len(data)

    def reload(self, **kwargs):
        pass

    def download_as_bytes(self, **kwargs):
        return self.data


class StorageMetadataTests(unittest.TestCase):
    def setUp(self):
        self.storage = load_module("storage_metadata_offline", "cloud_storage.py", dependencies())
        self.ref, self.blob = Ref(), Blob()
        self.storage._media_ref = Mock(return_value=self.ref)
        self.storage._bucket = Mock(return_value=types.SimpleNamespace(blob=lambda path: self.blob))

        def owner_context(session, project):
            if session != "owner" or project != "project":
                raise self.storage.CloudStorageError("Project not found or access denied.")
            return "uid", None, None

        self.storage._context = Mock(side_effect=owner_context)
        self.details = {"mood": "Calm", "version_name": "Piano take", "feedback": "Less percussion",
                        "parent_version_id": "previous-media", "generation_id": "a" * 64,
                        "attempt_id": "b" * 32}

    def save(self, **kwargs):
        return self.storage.save_audio("owner", "project", b"ID3-saved-audio", prompt="Night street", **kwargs)

    def test_save_load_restores_all_details(self):
        media_id = self.save(metadata=self.details)
        loaded = self.storage.load_media("owner", "project", media_id)
        self.assertEqual(loaded["data"], b"ID3-saved-audio")
        for field, value in self.details.items():
            self.assertEqual(loaded[field], value)

    def test_rename_keeps_id_path_and_audio_without_uploading(self):
        media_id = self.save(metadata=self.details)
        old_path, old_uploads = self.ref.record["storage_path"], self.blob.uploads
        returned = self.storage.update_audio_metadata("owner", "project", media_id, {"version_name": "Final calm mix"})
        self.assertEqual(returned, media_id)
        self.assertEqual(self.blob.uploads, old_uploads)
        self.assertEqual(self.ref.record["storage_path"], old_path)
        self.assertEqual(self.ref.record["version_name"], "Final calm mix")
        self.assertEqual(self.ref.record["feedback"], "Less percussion")

    def test_old_record_without_details_remains_readable(self):
        media_id = self.save()
        loaded = self.storage.load_media("owner", "project", media_id)
        self.assertNotIn("mood", loaded)
        self.assertEqual(version_metadata(loaded), {})

    def test_other_user_cannot_update_details(self):
        media_id = self.save(metadata=self.details)
        before = deepcopy(self.ref.record)
        with self.assertRaises(self.storage.CloudStorageError):
            self.storage.update_audio_metadata("other", "project", media_id, {"version_name": "Changed"})
        self.assertEqual(self.ref.record, before)

    def test_protected_field_and_oversize_feedback_never_save(self):
        for bad in ({"owner_id": "other"}, {"storage_path": "elsewhere"}, {"feedback": "x" * 10001}):
            with self.subTest(bad=list(bad)), self.assertRaises(self.storage.CloudStorageError):
                self.save(metadata=bad)
        self.assertIsNone(self.blob.data)

    def test_failed_details_write_can_retry_without_duplicate_media(self):
        self.ref.fail_update = True
        with self.assertRaises(self.storage.CloudStorageError):
            self.save(metadata=self.details)
        path = self.ref.record["storage_path"]
        self.ref.fail_update = False
        media_id = self.save(metadata=self.details)
        self.assertEqual(self.ref.record["storage_path"], path)
        self.assertEqual(self.storage.load_media("owner", "project", media_id)["mood"], "Calm")


class MetadataContractTests(unittest.TestCase):
    def test_job_adapter_preserves_revision_and_derives_mood(self):
        details = version_metadata({"signature": ["Scene", "Calm", "Music", 10], "provider_id": "a" * 64,
                                    "parent_version_id": "previous", "feedback": "Slower pacing"})
        self.assertEqual(details, {"mood": "Calm", "generation_id": "a" * 64,
                                   "parent_version_id": "previous", "feedback": "Slower pacing"})

    def test_blank_name_rejected_and_omitted_fields_preserved(self):
        with self.assertRaises(ValueError):
            validate_metadata({"version_name": "   "})
        self.assertEqual(validate_metadata(None), {})
        self.assertEqual(version_metadata({"name": "My edit", "version_name": "Old name"}),
                         {"version_name": "My edit"})

    def test_generated_take_and_reopened_file_share_one_tray_entry(self):
        state = workspace({}, "project")
        generated = {"data": b"audio", "filename": "track.mp3", "generation_id": "a" * 64,
                     "prompt": "Night street", "mood": "Calm", "version_name": "Piano take"}
        original = remember_version(state, generated)
        reopened = remember_version(state, {**generated, "id": "b" * 64})
        self.assertEqual(original, reopened)
        self.assertEqual(len(state["versions"]), 1)
        self.assertEqual(state["versions"][original]["name"], "Piano take")

    def test_two_provider_takes_stay_distinct_even_with_same_bytes(self):
        state = workspace({}, "project")
        first = remember_version(state, {"data": b"same", "generation_id": "first"})
        second = remember_version(state, {"data": b"same", "generation_id": "second"})
        self.assertNotEqual(first, second)

    def test_reopening_in_fresh_workspace_restores_name_and_mood(self):
        saved = {"data": b"audio", "filename": "track.mp3", "version_name": "Final piano",
                 "mood": "Calm", "feedback": "Less percussion", "parent_version_id": "previous"}
        state = workspace({}, "project")
        identity = remember_version(state, saved)
        restored = state["versions"][identity]
        self.assertEqual((restored["name"], restored["mood"], restored["feedback"]),
                         ("Final piano", "Calm", "Less percussion"))

    def test_completed_job_passes_revision_details_to_private_save(self):
        deps = dependencies()
        deps["cloud_storage"] = types.SimpleNamespace(CloudStorageError=BackendError, save_audio=Mock())
        deps["mvp.provider_usage"] = types.SimpleNamespace(observe=Mock())
        deps["mvp.generation_usage"] = types.SimpleNamespace(daily_limit=Mock(), daily_ref=Mock(), utc_day=Mock())
        deps["mvp.audio"] = types.SimpleNamespace(StableAudioError=BackendError, fetch_audio_result=Mock(), start_audio_generation=Mock())
        jobs = load_module("generation_metadata_offline", "mvp/generation_jobs.py", deps)
        job = {"status": "pending", "provider_id": "a" * 64, "prompt": "Night street", "duration": 10,
               "signature": ["Night street", "Calm", "Ambience", 10], "feedback": "Less rain", "parent_version_id": "previous"}
        jobs._claim_check = Mock(return_value=types.SimpleNamespace(to_dict=lambda: job))
        jobs.fetch_audio_result = Mock(return_value=b"audio")
        jobs.save_audio = Mock(return_value="saved-id")
        jobs._write = Mock()
        self.assertEqual(jobs.check("session", "project", None, "fake-key"), b"audio")
        details = jobs.save_audio.call_args.kwargs["metadata"]
        self.assertEqual((details["mood"], details["feedback"], details["parent_version_id"]),
                         ("Calm", "Less rain", "previous"))
        self.assertEqual(jobs._write.call_args.args[1]["media_id"], "saved-id")

    def test_result_rehydrates_saved_name_over_original_job_name(self):
        deps = dependencies()
        deps["streamlit"] = types.SimpleNamespace()
        deps["cloud_storage"] = types.SimpleNamespace(load_media=Mock())
        deps["mvp.generation_jobs"] = types.ModuleType("mvp.generation_jobs")
        deps["mvp.audio"] = types.SimpleNamespace(StableAudioError=BackendError)
        deps["mvp.generation_usage"] = types.SimpleNamespace(user_allowance=Mock())
        ui = load_module("generation_ui_metadata_offline", "generation_ui.py", deps)
        job = {"prompt": "Night street", "duration": 10, "signature": ["Night", "Calm", "Music", 10],
               "provider_id": "a" * 64, "version_name": "Original take", "feedback": "Less percussion"}
        result = ui._result(job, b"audio", {"id": "b" * 64, "version_name": "Renamed piano", "mood": "Calm"})
        self.assertEqual(result["version_name"], "Renamed piano")
        self.assertEqual(result["feedback"], "Less percussion")
        self.assertEqual(result["id"], "b" * 64)

    def test_completed_audio_is_not_relabelled_as_another_browsers_job(self):
        deps = dependencies()
        deps['streamlit'] = types.SimpleNamespace()
        deps['cloud_storage'] = types.SimpleNamespace(load_media=Mock())
        deps['mvp.generation_jobs'] = types.ModuleType('mvp.generation_jobs')
        deps['mvp.audio'] = types.SimpleNamespace(StableAudioError=BackendError)
        deps['mvp.generation_usage'] = types.SimpleNamespace(user_allowance=Mock())
        ui = load_module('generation_result_race', 'generation_ui.py', deps)
        original = {'attempt_id':'first','provider_id':'provider1','prompt':'First prompt'}
        newer = {'attempt_id':'second','provider_id':'provider2','prompt':'Second prompt','status':'pending'}
        self.assertIs(ui._completed_job(original,newer), original)
        ready = {**original,'status':'ready','media_id':'saved-first'}
        self.assertEqual(ui._completed_job(original,ready)['media_id'],'saved-first')


if __name__ == "__main__":
    unittest.main()
