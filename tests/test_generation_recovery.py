"""Local integration tests. Set FIRESTORE_EMULATOR_HOST=127.0.0.1:PORT to run."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from os import environ
from pathlib import Path
from threading import Barrier, Event
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from google.api_core.exceptions import DeadlineExceeded
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from cloud_storage import CloudStorageError
from firebase_backend import BackendError
from mvp import generation_jobs as jobs
from mvp.audio import StableAudioError
from mvp.generation_usage import admin_report, user_allowance
import firebase_backend as backend

ROOT = Path(__file__).resolve().parents[1]
PROVIDER_ID = "b" * 64
REQUEST = ("Rain on pavement", 10, ("Rain", "Calm", "Ambience", 10), "test-key")


@skipUnless(environ.get("FIRESTORE_EMULATOR_HOST", "").startswith("127.0.0.1:"),
            "requires a local Firestore emulator")
class RecoveryTests(TestCase):
    def setUp(self):
        db = firestore.Client(project="demo-scenesound", credentials=AnonymousCredentials())
        self.addCleanup(db.close)
        self.db = db
        self.enterContext(patch.dict(environ, {"SCENESOUND_DAILY_GENERATION_LIMIT": "unlimited",
                                              "SCENESOUND_ERROR_GITHUB_ISSUE": "", "SCENESOUND_ALERT_WEBHOOK_URL": "",
                                              "SCENESOUND_USAGE_GITHUB_TOKEN": ""}))
        for module in ("firebase_backend", "mvp.generation_jobs", "project_state", "cloud_storage"):
            self.enterContext(patch(f"{module}._clients", return_value=(None, db)))
        self.enterContext(patch("firebase_backend.require_user", side_effect=lambda session: session))
        self.enterContext(patch("firebase_ui.require_user", side_effect=lambda session: session))
        self.session = {"uid": uuid4().hex}
        self.project_id = uuid4().hex
        db.collection("projects").document(self.project_id).set({"owner_id": self.session["uid"], "title": "Member 5 QA test project"})
        self.post = self.enterContext(patch("mvp.generation_jobs.start_audio_generation", return_value=PROVIDER_ID))
        self.fetch = self.enterContext(patch("mvp.generation_jobs.fetch_audio_result", return_value=b"ID3-fixture"))
        self.save = self.enterContext(patch("mvp.generation_jobs.save_audio", return_value="saved-media"))

    def read(self):
        return jobs.read_job(self.session, self.project_id)

    def test_two_sessions_compete_for_same_submission(self):
        barrier = Barrier(2)

        def submit_once():
            snapshot = self.read()
            barrier.wait(timeout=10)
            try:
                jobs.submit(self.session, self.project_id, snapshot.update_time, *REQUEST)
                return "sent"
            except jobs.JobChanged:
                return "already handled"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: submit_once(), range(2)))
        self.assertCountEqual(results, ["sent", "already handled"])
        self.post.assert_called_once()
        self.assertEqual(self.read().to_dict()["provider_id"], PROVIDER_ID)
        with self.assertRaises(BackendError):
            jobs.read_job({"uid": "another-user"}, self.project_id)

    def test_lookup_timeout_and_late_click_do_not_repeat_post(self):
        old = self.read()
        jobs.submit(self.session, self.project_id, old.update_time, *REQUEST)
        self.fetch.side_effect = [StableAudioError("Check again"), None, b"audio"]
        with self.assertRaises(StableAudioError):
            jobs.check(self.session, self.project_id, self.read().update_time, "key")
        self.assertIsNone(jobs.check(self.session, self.project_id, self.read().update_time, "key"))
        self.assertEqual(jobs.check(self.session, self.project_id, self.read().update_time, "key"), b"audio")
        self.assertEqual(self.read().to_dict()["status"], "ready")
        with self.assertRaises(jobs.JobChanged):
            jobs.submit(self.session, self.project_id, old.update_time, *REQUEST)
        self.post.assert_called_once()
        self.assertEqual([c.args[0] for c in self.fetch.call_args_list], [PROVIDER_ID] * 3)
        jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)  # An intentional new take is allowed.
        self.assertEqual(self.post.call_count, 2)

    def test_expired_check_can_resume_and_old_checker_cannot_overwrite_result(self):
        jobs.submit(self.session, self.project_id, None, *REQUEST)
        # Simulate a worker exiting after the claim and a later browser taking over.
        with patch.object(jobs, "CHECK_LEASE", timedelta(seconds=-1)):
            stale = jobs._claim_check(self.session, self.project_id, self.read().update_time)
        self.assertEqual(jobs.check(self.session, self.project_id, self.read().update_time, "key"), b"ID3-fixture")
        with self.assertRaises(jobs.JobChanged):
            jobs._write(stale, {"status": "failed", "check_until": None})
        self.assertEqual(self.read().to_dict()["status"], "ready")
        self.post.assert_called_once()
        self.fetch.assert_called_once_with(PROVIDER_ID, "key")

    def test_interrupted_save_releases_check_for_same_generation(self):
        jobs.submit(self.session, self.project_id, None, *REQUEST)
        self.save.side_effect = [CloudStorageError("Temporary storage error"), "restored-media"]
        with self.assertRaises(CloudStorageError):
            jobs.check(self.session, self.project_id, self.read().update_time, "key")
        snapshot = self.read()
        self.assertFalse(jobs.check_in_progress(snapshot.to_dict()))
        jobs.check(self.session, self.project_id, snapshot.update_time, "key")
        self.assertEqual(self.read().to_dict()["media_id"], "restored-media")
        self.post.assert_called_once()
        self.assertEqual(user_allowance(self.session)["used"], 1)

    def test_lost_database_acknowledgement_reconciles_without_a_second_post(self):
        write = jobs._write

        def lose_ack(snapshot, fields):
            result = write(snapshot, fields)
            if fields["status"] == "pending":
                raise DeadlineExceeded("lost acknowledgement")
            return result

        with patch.object(jobs, "_write", side_effect=lose_ack):
            jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
        self.post.assert_called_once()
        self.assertEqual(self.read().to_dict()["provider_id"], PROVIDER_ID)

    def test_uncertain_submission_requires_explicit_dismissal(self):
        self.post.side_effect = StableAudioError("Submission timed out")
        jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
        self.assertEqual(self.read().to_dict()["status"], "uncertain")
        with self.assertRaises(jobs.JobChanged):
            jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
        self.post.assert_called_once()
        jobs.forget(self.session, self.project_id, self.read().update_time)
        self.assertEqual(self.read().to_dict()["status"], "dismissed")

    def test_controlled_provider_timeout_delivers_one_alert(self):
        from test_render_monitoring import local_alert_receiver

        self.post.side_effect = StableAudioError("Submission timed out")
        with local_alert_receiver() as (_, _, received):
            jobs.submit(self.session, self.project_id, None, *REQUEST)
            job = self.read().to_dict()
            self.assertEqual(job["status"], "uncertain")
            self.assertEqual(received, [{"text": f"SceneSound generation: {job['issue']}. Attempt {job['attempt_id']}."}])
            with self.assertRaises(jobs.JobChanged):
                jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
            self.assertEqual(len(received), 1)
            self.post.assert_called_once()

    def test_provider_timeout_alerts_github_while_services_are_healthy(self):
        from test_render_monitoring import local_alert_receiver
        from tools.check_live_health import run
        from requests import Response

        self.post.side_effect = StableAudioError("Sensitive provider response")
        accepted = Response()
        accepted.status_code = 201
        with local_alert_receiver() as (origin, _, webhooks), patch.dict(environ, {
            "SCENESOUND_ERROR_GITHUB_ISSUE": "test-team/test-project#17",
            "SCENESOUND_USAGE_GITHUB_ISSUE": "",
            "SCENESOUND_USAGE_GITHUB_TOKEN": "local-test-token",
        }), patch("requests.post", return_value=accepted) as comment:
            self.assertTrue(run(origin, origin, retry_delay=0))
            jobs.submit(self.session, self.project_id, None, *REQUEST)
            job = self.read().to_dict()
            with self.assertRaises(jobs.JobChanged):
                jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
            comment.assert_called_once_with(
                "https://api.github.com/repos/test-team/test-project/issues/17/comments",
                headers={"Authorization": "Bearer local-test-token"},
                json={"body": f"SceneSound generation: Submission unconfirmed. Attempt {job['attempt_id']}."},
                timeout=(3, 5), allow_redirects=False,
            )
            self.assertEqual(webhooks, [])
            self.assertEqual(job["status"], "uncertain")
            self.assertEqual(user_allowance(self.session)["used"], 1)
            self.post.assert_called_once()

    def test_unavailable_webhook_preserves_provider_error_and_quota(self):
        from urllib.error import URLError

        self.post.side_effect = StableAudioError("Submission timed out")
        with patch.dict(environ, {"SCENESOUND_ALERT_WEBHOOK_URL": "https://example.invalid/test"}), \
                patch("operations_alerts.urlopen", side_effect=URLError("offline")):
            jobs.submit(self.session, self.project_id, None, *REQUEST)
        self.assertEqual(self.read().to_dict()["status"], "uncertain")
        self.assertEqual(user_allowance(self.session)["used"], 1)
        self.post.assert_called_once()

    def test_default_limit_blocks_fifth_generation_across_projects(self):
        environ.pop("SCENESOUND_DAILY_GENERATION_LIMIT")
        with patch("streamlit.secrets", {}):
            for _ in range(4):
                jobs.submit(self.session, self.project_id, self.read().update_time, *REQUEST)
                jobs.check(self.session, self.project_id, self.read().update_time, "key")
            app = AppTest.from_string("""
import streamlit as st
from generation_ui import generation_controls
generation_controls(st.session_state["project"], "Rain on pavement", 10, ("Rain", "Calm", "Ambience", 10))
""")
            app.secrets["STABILITY_API_KEY"] = "test-key"
            app.session_state["firebase_session"] = self.session
            app.session_state["project"] = {"id": self.project_id}
            app.run()
            generate = next(button for button in app.button if button.label == "Generate audio")
            self.assertTrue(generate.disabled)
            other_project = backend.create_project(self.session, "Member 5 quota test")
            with self.assertRaisesRegex(BackendError, "daily generation limit"):
                jobs.submit(self.session, other_project, None, *REQUEST)
            allowance = user_allowance(self.session)
        self.assertEqual(allowance["limit"], 4)
        self.assertEqual(allowance["used"], 4)
        self.assertEqual(self.post.call_count, 4)
        self.assertEqual(self.read().to_dict()["status"], "ready")

    def test_last_slot_is_atomic_across_projects_and_independent_for_other_users(self):
        self.enterContext(patch.dict(environ, {"SCENESOUND_DAILY_GENERATION_LIMIT": "1"}))
        second = backend.create_project(self.session, "Member 5 QA concurrent project")
        barrier = Barrier(2)

        def compete(project_id):
            barrier.wait(timeout=10)
            try:
                jobs.submit(self.session, project_id, None, *REQUEST)
                return "submitted"
            except BackendError as error:
                return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(compete, [self.project_id, second]))
        self.assertIn("submitted", results)
        self.assertTrue(any("daily generation limit" in result for result in results))
        self.post.assert_called_once()
        self.assertEqual(user_allowance(self.session)["used"], 1)
        other = {"uid": uuid4().hex}
        project = backend.create_project(other, "Member 5 QA separate user")
        jobs.submit(other, project, None, *REQUEST)
        self.assertEqual(user_allowance(other)["used"], 1)
        self.assertEqual(self.post.call_count, 2)

    def test_rejection_refunds_once_and_revision_history_is_preserved(self):
        self.post.side_effect = StableAudioError("Moderated", status_code=403)
        jobs.submit(self.session, self.project_id, None, *REQUEST)
        failed = self.read()
        self.assertEqual(user_allowance(self.session)["used"], 0)
        self.post.side_effect = None
        jobs.submit(self.session, self.project_id, failed.update_time, *REQUEST,
                    parent_version_id="saved-version-1", feedback="Less rain")
        job = self.read().to_dict()
        self.assertEqual(job["parent_version_id"], "saved-version-1")
        self.assertEqual(job["feedback"], "Less rain")
        self.assertEqual(jobs.get_attempt(self.session, self.project_id, job["attempt_id"])["feedback"], "Less rain")
        with self.assertRaises(BackendError):
            jobs.get_attempt({"uid": "other"}, self.project_id, job["attempt_id"])
        old = self.db.collection("generation_attempts").document(failed.to_dict()["attempt_id"]).get().to_dict()
        self.assertEqual((old["status"], old["charged"]), ("failed", False))
        self.assertEqual(old["project_id"], self.project_id)
        self.assertEqual(old["owner_id"], self.session["uid"])
        self.assertEqual(user_allowance(self.session)["used"], 1)

    def test_admin_guarded_report_and_revocation(self):
        profile = self.db.collection("profiles").document(self.session["uid"])
        profile.set({"role": "client"})
        with self.assertRaises(BackendError):
            admin_report(self.session)
        jobs.submit(self.session, self.project_id, None, *REQUEST)
        profile.update({"role": "admin"})
        report = admin_report(self.session)
        active = next(row for row in report["active"] if row["project_id"] == self.project_id)
        self.assertEqual(active["owner_id"], self.session["uid"])
        self.assertNotIn("prompt", active)
        app = self.open_signed_in_project()
        app.checkbox(key="show_generation_admin").check().run()
        self.assertFalse(app.exception)
        self.assertIn("admin_readiness", [button.key for button in app.button])
        profile.update({"role": "client"})
        with self.assertRaises(BackendError):
            admin_report(self.session)
        app.run()
        self.assertNotIn("admin_readiness", [button.key for button in app.button])

    def test_new_utc_day_has_a_fresh_allowance(self):
        self.enterContext(patch.dict(environ, {"SCENESOUND_DAILY_GENERATION_LIMIT": "1"}))
        with patch("mvp.generation_jobs.utc_day", return_value="2026-12-08"):
            jobs.submit(self.session, self.project_id, None, *REQUEST)
        with patch("mvp.generation_usage.utc_day", return_value="2026-12-09"):
            self.assertEqual(user_allowance(self.session)["used"], 0)
        with patch("mvp.generation_usage.utc_day", return_value="2026-12-08"):
            self.assertEqual(user_allowance(self.session)["used"], 1)

    def open_signed_in_project(self, page="generate"):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
        app.secrets["STABILITY_API_KEY"] = "test-key"
        app.secrets["SCENESOUND_REQUIRE_HTTPONLY_COOKIE"] = True
        app.session_state["firebase_session"] = self.session
        app.session_state["firebase_user_id"] = self.session["uid"]
        app.session_state["active_project_id"] = self.project_id
        # AppTest.switch_page accepts files; the studio registers callable routes.
        app._page_hash = calc_hash(page)
        app.run()
        self.assertFalse(app.exception)
        return app

    def click(self, app, label):
        buttons = {button.label: button for button in app.button}
        self.assertIn(label, buttons, ([message.value for message in app.error], list(buttons)))
        buttons[label].click().run()
        self.assertFalse(app.exception)

    def test_other_browser_refreshes_without_polling_again(self):
        checking, resume = Event(), Event()

        def wait_for_result(*args):
            checking.set()
            self.assertTrue(resume.wait(15))
            return b"ID3-fixture"

        self.fetch.side_effect = wait_for_result
        jobs.submit(self.session, self.project_id, None, *REQUEST)
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(jobs.check, self.session, self.project_id, self.read().update_time, "key")
            try:
                self.assertTrue(checking.wait(10))
                other = self.open_signed_in_project()
                self.click(other, "Refresh job status")
                labels = [button.label for button in other.button]
                self.assertNotIn("Forget pending request", labels)
                self.assertNotIn("Check generation status", labels)
            finally:
                resume.set()
            self.assertEqual(first.result(timeout=10), b"ID3-fixture")
        self.click(other, "Refresh job status")
        self.assertIn("Open completed audio", [button.label for button in other.button])
        self.post.assert_called_once()
        self.fetch.assert_called_once_with(PROVIDER_ID, "key")

    def test_reopen_in_fresh_streamlit_sessions(self):
        audio = (ROOT / "examples/scenesound_generated.mp3").read_bytes()
        self.fetch.return_value = audio
        scene = self.open_signed_in_project("scene")
        scene.text_area(key=f"{self.project_id}_brief_scene").set_value("Rain on pavement with distant traffic.")
        self.click(scene, "Create prompt")
        first = self.open_signed_in_project()
        self.click(first, "Generate audio")
        self.assertEqual(self.read().to_dict()["status"], "pending")

        reopened = self.open_signed_in_project()  # New session with only the account and project selected.
        self.click(reopened, "Check generation status")
        self.assertTrue(any('id="audio"' in item.proto.srcdoc for item in reopened.get("iframe")))
        self.save.assert_called_once()
        self.assertEqual(self.read().to_dict()["media_id"], "saved-media")

        restored = self.open_signed_in_project()
        with patch("generation_ui.load_media", return_value={"id": "saved-media", "data": audio}) as load:
            self.click(restored, "Open completed audio")
            load.assert_called_once_with(self.session, self.project_id, "saved-media")
        self.assertTrue(any('id="audio"' in item.proto.srcdoc for item in restored.get("iframe")))
        self.assertEqual(user_allowance(self.session)["used"], 1)
        self.post.assert_called_once()
        self.fetch.assert_called_once_with(PROVIDER_ID, "test-key")
