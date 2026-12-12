"""Full local integration with Auth, Firestore, Storage, and actual FFmpeg."""
from array import array
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import sqrt
import multiprocessing
import os
import socket
import subprocess
import time
from threading import Event
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

import firebase_admin
from firebase_admin import auth, credentials
from google.oauth2.credentials import Credentials
import requests
import streamlit as st

import firebase_backend as backend
from cloud_storage import list_media, load_media, save_audio
from mvp import generation_jobs as jobs
from mvp.generation_usage import admin_report, user_allowance
from mvp import preview_cache
from mvp.preview_cache import build_project_preview
from scene_preview import PreviewError, create_preview, probe_video_metadata

LOCAL = (os.getenv("FIRESTORE_EMULATOR_HOST", "").startswith("127.0.0.1:")
         and os.getenv("FIREBASE_AUTH_EMULATOR_HOST", "").startswith("127.0.0.1:")
         and os.getenv("STORAGE_EMULATOR_HOST", "").startswith("http://127.0.0.1:"))
ROOT = Path(__file__).resolve().parents[1]


def audio_rms(movie):
    decoded = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-vn", "-ac", "1", "-f", "f32le", "pipe:1"],
        input=movie, capture_output=True, check=True, timeout=20,
    )
    samples = array("f", decoded.stdout)
    return sqrt(sum(sample * sample for sample in samples) / len(samples))


class EmulatorCredential(credentials.Base):
    def get_credential(self):
        return Credentials("owner")  # Local emulator credential.


def run_local_worker(listener, render_started=None):
    """Run the actual worker API with a disposable emulator identity."""
    import uvicorn
    import worker_service

    firebase_admin.initialize_app(EmulatorCredential(), {"projectId": "demo-scenesound"}, name="scenesound")
    if render_started is not None:
        def wait_for_shutdown(*args, **kwargs):
            render_started.set()
            Event().wait(60)
            raise AssertionError("Test worker was never interrupted")
        worker_service.create_preview = wait_for_shutdown
    server = uvicorn.Server(uvicorn.Config(worker_service.app, log_level="error"))
    server.run(sockets=[listener])


@skipUnless(LOCAL, "requires all three local Firebase emulators")
class MediaFlowTests(TestCase):
    def setUp(self):
        app = firebase_admin.initialize_app(EmulatorCredential(), {"projectId": "demo-scenesound"}, name="scenesound")
        self.addCleanup(firebase_admin.delete_app, app)
        backend._clients.cache_clear()
        self.addCleanup(backend._clients.cache_clear)
        self.enterContext(patch.object(st, "secrets", {"firebase": {
            "storage_bucket": "demo-scenesound.appspot.com", "web_api_key": "emulator"}}))
        self.enterContext(patch.dict(os.environ, {"SCENESOUND_DAILY_GENERATION_LIMIT": "1"}))

        def sign_in_local():
            name = uuid4().hex
            email = f"{name}@example.test"
            password = uuid4().hex
            auth.create_user(email=email, password=password, email_verified=True, app=app)
            post = requests.post
            auth_host = os.environ["FIREBASE_AUTH_EMULATOR_HOST"]

            def local_post(url, **kwargs):
                self.assertEqual(url, "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword")
                return post(f"http://{auth_host}/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword", **kwargs)

            with patch("firebase_backend.requests.post", side_effect=local_post):
                return backend.sign_in(email, password)

        self.owner = sign_in_local()
        self.other = sign_in_local()
        self.project = backend.create_project(self.owner, "Member 5 QA · private preview")

    def test_pending_job_to_saved_audio_preview_and_permission_checks(self):
        audio = (ROOT / "examples/scenesound_generated.mp3").read_bytes()
        video = (ROOT / "examples/preview-demo.mp4").read_bytes()
        project = self.project
        owner = self.owner
        with patch("mvp.audio.requests.post") as post, patch("mvp.audio.requests.get") as get:
            post.return_value.status_code = 202
            post.return_value.json.return_value = {"id": "b" * 64}
            jobs.submit(owner, project, None, "Night rain", 10, ["Night rain", "Calm", "Ambience", 10], "fake")
            state = jobs.read_job(owner, project)
            get.return_value.status_code = 202
            self.assertIsNone(jobs.check(owner, project, state.update_time, "fake"))
            get.return_value.status_code = 200
            get.return_value.headers = {"Content-Type": "audio/mpeg"}
            get.return_value.content = audio
            jobs.check(owner, project, jobs.read_job(owner, project).update_time, "fake")
            saved = jobs.read_job(owner, project).to_dict()
            restored = load_media(owner, project, saved["media_id"])
            self.assertEqual(restored["data"], audio)

            settings = dict(volume=1.0, fade=0.0, keep_original=False, original_volume=1.0, source="generated")
            with patch("mvp.preview_cache.create_preview", wraps=create_preview) as render:
                first, cached = build_project_preview(owner, project, video, audio, 2, **settings)
                self.assertTrue(cached)
                second, _ = build_project_preview(owner, project, video, audio, 2, **settings)
                self.assertEqual(first, second)
                self.assertEqual(render.call_count, 1)
                self.assertAlmostEqual(probe_video_metadata(first)["duration"], 2, delta=0.1)
                quieter, _ = build_project_preview(owner, project, video, audio, 2, **dict(settings, volume=0.2))
                self.assertLess(audio_rms(quieter), audio_rms(first) * 0.4)
                self.assertEqual(render.call_count, 2)
                alternate_audio = (ROOT / "examples/scenesound_test.mp3").read_bytes()
                new_mix, _ = build_project_preview(owner, project, video, alternate_audio, 2, **settings)
                self.assertNotEqual(new_mix, first)
                new_clip, _ = build_project_preview(owner, project, first, audio, 1, **settings)
                self.assertAlmostEqual(probe_video_metadata(new_clip)["duration"], 1, delta=0.1)
                self.assertEqual(render.call_count, 4)
                with self.assertRaises(backend.BackendError):
                    build_project_preview(self.other, project, video, audio, 2, **settings)
                with self.assertRaises(backend.BackendError):
                    load_media(self.other, project, saved["media_id"])
                self.assertEqual(render.call_count, 4)
            self.assertEqual(user_allowance(owner)["used"], 1)
            self.assertEqual(user_allowance(self.other)["used"], 0)
            post.assert_called_once()

        with self.assertRaises(backend.BackendError):
            admin_report(owner)
        uid = backend.require_user(self.other)["uid"]
        _, db = backend._clients()
        db.collection("profiles").document(uid).update({"role": "admin"})
        report = admin_report(self.other)
        self.assertTrue(any(row["project_id"] == project for row in report["recent"]))
        with self.assertRaises(backend.BackendError):
            load_media(self.other, project, saved["media_id"])
        backend.sign_out(self.other)
        with self.assertRaises(backend.BackendError):
            admin_report(self.other)

    def test_worker_restart_recovers_preview_without_another_generation(self):
        audio = (ROOT / "examples/scenesound_generated.mp3").read_bytes()
        video = (ROOT / "examples/preview-demo.mp4").read_bytes()
        context = multiprocessing.get_context("spawn")
        listener = self.enterContext(socket.socket())
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        self.enterContext(patch.dict(os.environ, {
            "SCENESOUND_WORKER_URL": origin, "WORKER_SHARED_SECRET": uuid4().hex,
            "FIREBASE_STORAGE_BUCKET": "demo-scenesound.appspot.com",
        }))

        def stop(process):
            if process.is_alive():
                process.kill()
            process.join(10)

        def start_worker(render_started=None):
            process = context.Process(target=run_local_worker, args=(listener, render_started))
            process.start()
            self.addCleanup(stop, process)
            deadline = time.monotonic() + 20
            while process.is_alive() and time.monotonic() < deadline:
                try:
                    if requests.get(origin + "/health", timeout=0.3).ok:
                        return process
                except requests.RequestException:
                    time.sleep(0.1)
            self.fail("Local preview worker did not become healthy")

        def preview():
            return build_project_preview(self.owner, self.project, video, audio, 2, volume=1.0,
                                         fade=0.0, keep_original=False, original_volume=1.0, source="test")

        started = context.Event()
        first = start_worker(started)
        with patch.object(preview_cache, "WORKER_WAIT_SECONDS", 0), \
                self.assertRaisesRegex(PreviewError, "worker may still be rendering"):
            preview()
        self.assertTrue(started.wait(10))
        stop(first)
        start_worker()
        with self.assertRaisesRegex(backend.BackendError, "being built"):
            preview()
        _, db = backend._clients()
        project = db.collection("projects").document(self.project)
        leases = list(project.collection("preview_cache").stream())
        self.assertEqual(len(leases), 1)
        # Advance only this test reservation to expiry instead of sleeping six minutes.
        leases[0].reference.update({"lease_until": datetime.now(timezone.utc) - timedelta(seconds=1)})
        with patch.object(preview_cache.requests, "post", wraps=requests.post) as dispatch:
            movie, saved = preview()
            self.assertTrue(saved)
            self.assertEqual(preview()[0], movie)
            self.assertEqual([call.args[0] for call in dispatch.call_args_list], [origin + "/render-preview"])
        self.assertAlmostEqual(probe_video_metadata(movie)["duration"], 2, delta=0.1)
        self.assertGreater(audio_rms(movie), 0)
        media_id = leases[0].reference.get().to_dict()["media_id"]
        self.assertEqual(load_media(self.owner, self.project, media_id)["data"], movie)
        self.assertEqual([row["id"] for row in list_media(self.owner, self.project)], [media_id])
        self.assertFalse(jobs.read_job(self.owner, self.project).exists)
        self.assertEqual(user_allowance(self.owner)["used"], 0)

    def test_two_sessions_checking_during_save_link_the_same_private_mp3(self):
        audio = (ROOT / "examples/scenesound_generated.mp3").read_bytes()
        saved, resume = Event(), Event()

        def pause_after_save(*args, **kwargs):
            media_id = save_audio(*args, **kwargs)
            saved.set()
            self.assertTrue(resume.wait(10))
            return media_id

        project, owner = self.project, self.owner
        with patch.object(jobs, "start_audio_generation", return_value="b" * 64) as post, \
                patch.object(jobs, "fetch_audio_result", return_value=audio) as fetch, \
                patch.object(jobs, "save_audio", side_effect=pause_after_save) as save:
            jobs.submit(owner, project, None, "Night rain", 10, ["Rain", "Calm", "Ambience", 10], "fake")
            before = jobs.read_job(owner, project)
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(jobs.check, owner, project, before.update_time, "fake")
                try:
                    self.assertTrue(saved.wait(10))
                    checking = jobs.read_job(owner, project)
                    for view in (before, checking):
                        with self.assertRaises(jobs.JobChanged):
                            jobs.check(owner, project, view.update_time, "fake")
                    with self.assertRaises(jobs.JobChanged):
                        jobs.forget(owner, project, checking.update_time)
                finally:
                    resume.set()
                self.assertEqual(first.result(timeout=10), audio)

            job = jobs.read_job(owner, project).to_dict()
            self.assertEqual(job["status"], "ready")
            attempt = jobs.get_attempt(owner, project, job["attempt_id"])
            self.assertEqual((attempt["status"], attempt["media_id"]), ("ready", job["media_id"]))
            self.assertEqual([row["id"] for row in list_media(owner, project)], [job["media_id"]])
            self.assertEqual(load_media(owner, project, job["media_id"])["data"], audio)
            self.assertEqual(user_allowance(owner)["used"], 1)
            post.assert_called_once()
            fetch.assert_called_once_with("b" * 64, "fake")
            save.assert_called_once()

    def test_parallel_preview_actions_share_one_render_and_failures_can_be_retried(self):
        source = (ROOT / "examples/preview-demo.mp4").read_bytes()
        audio = (ROOT / "examples/scenesound_generated.mp3").read_bytes()
        started, release = Event(), Event()

        def build():
            return build_project_preview(self.owner, self.project, source, audio, 1, volume=1.0, fade=0.0,
                                         keep_original=False, original_volume=1.0, source="generated")

        def delayed_render(*args, **kwargs):
            started.set()
            if not release.wait(15):
                raise AssertionError("The parallel test did not release the renderer")
            return create_preview(*args, **kwargs)

        with patch("mvp.preview_cache.create_preview", side_effect=ValueError("injected render failure")):
            with self.assertRaisesRegex(ValueError, "injected"):
                build()
        with patch("mvp.preview_cache.create_preview", side_effect=delayed_render) as render:
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(build)
                try:
                    self.assertTrue(started.wait(10))
                    with self.assertRaisesRegex(backend.BackendError, "being built"):
                        build()
                finally:
                    release.set()
                original, cached = first.result(timeout=20)
            self.assertTrue(cached)
            self.assertEqual(build(), (original, True))
            render.assert_called_once()
