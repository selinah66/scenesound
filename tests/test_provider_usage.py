"""Normal generation entry points, isolated Firestore, simulated provider and GitHub."""
from datetime import datetime, timedelta, timezone
import json
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import requests
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client
from streamlit.testing.v1 import AppTest

import firebase_backend as backend
from cloud_storage import CloudStorageError
from mvp import generation_jobs as jobs, provider_usage as usage


@unittest.skipUnless(os.getenv("FIRESTORE_EMULATOR_HOST", "").startswith("127.0.0.1:"), "requires loopback emulator")
class ProviderUsageTests(unittest.TestCase):
    def setUp(self):
        self.db = Client(project="demo-scenesound", credentials=AnonymousCredentials())
        self.addCleanup(self.db.close)
        self.uid = uuid4().hex
        self.session = {"uid": self.uid}
        self.project = uuid4().hex
        self.secret_prompt = "A private scene with distant footsteps"
        self.db.collection("projects").document(self.project).set({"owner_id": self.uid})
        self.profile = self.db.collection("profiles").document(self.uid)
        self.profile.set({"role": "admin"})
        self.enterContext(patch.dict(os.environ, {
            "SCENESOUND_USAGE_GITHUB_TOKEN": "fake-token", "SCENESOUND_USAGE_GITHUB_ISSUE": "test-team/test-repo#1",
            "SCENESOUND_DAILY_GENERATION_LIMIT": "4", "SCENESOUND_ALERT_WEBHOOK_URL": "",
            "SCENESOUND_ERROR_GITHUB_ISSUE": "",
        }))
        for module in (backend, jobs):
            self.enterContext(patch.object(module, "_clients", return_value=(None, self.db)))
        self.enterContext(patch.object(backend, "require_user", side_effect=lambda session: session))
        self.save = self.enterContext(patch.object(jobs, "save_audio", return_value="test-file"))
        self.comments = []
        self.post_count = 0
        self.github_status = 201
        self.submit_status = 202
        self.result_status = 202
        self.enterContext(patch("requests.sessions.Session.send", side_effect=self.respond))

    def respond(self, prepared, **kwargs):
        response = requests.Response()
        if prepared.url == "https://api.github.com/repos/test-team/test-repo/issues/1/comments":
            self.comments.append(json.loads(prepared.body)["body"])
            if self.github_status is None:
                raise requests.Timeout()
            response.status_code = self.github_status
        elif prepared.url.endswith("/stable-audio/text-to-audio"):
            self.post_count += 1
            if self.submit_status is None:
                raise requests.Timeout()
            response.status_code = self.submit_status
            response._content = json.dumps({"id": "a" * 64}).encode()
        elif prepared.url.endswith("/results/" + "a" * 64):
            response.status_code = self.result_status
            response._content = b"ID3-test"
            response.headers["Content-Type"] = "audio/mpeg"
        else:
            self.fail("Unexpected HTTP destination")
        return response

    def submit(self, key="provider-test-key"):
        jobs.submit(self.session, self.project, None, self.secret_prompt, 10,
                    (self.secret_prompt, "Calm", "Ambience", 10), key)

    def check(self):
        stamp = jobs.read_job(self.session, self.project).update_time
        return jobs.check(self.session, self.project, stamp, "provider-test-key")

    def rows(self):
        day = datetime.now(timezone.utc).date().isoformat()
        return [row for row in usage.usage_report(self.session, day) if row["project_id"] == self.project]

    def test_call_counts_cost_and_private_comments_through_generation(self):
        self.submit()
        with self.assertRaises(jobs.JobChanged):
            self.submit()
        self.check()
        self.result_status = 200
        self.save.side_effect = [CloudStorageError("test failure"), "test-file"]
        with self.assertRaises(CloudStorageError):
            self.check()
        self.check()
        rows = self.rows()
        self.assertEqual([row["outcome"] for row in reversed(rows)],
                         ["Accepted", "Processing", "Audio received", "Audio received"])
        self.assertEqual([row["estimated_credits"] for row in reversed(rows)], [None, None, 8, 0])
        self.assertTrue(all(row["tokens"] is None and row["delivery"] == "sent" for row in rows))
        self.assertEqual(self.post_count, 1)
        self.assertEqual(len(self.comments), 4)
        self.assertIn("8 estimated credits", self.comments[2])
        for text in self.comments:
            self.assertIn("tokens unavailable", text)
            for private in (self.secret_prompt, self.project, self.uid, "provider-test-key", "fake-token", "a" * 64):
                self.assertNotIn(private, text)
        self.profile.set({"role": "client"})
        with self.assertRaises(backend.BackendError):
            self.rows()
        with self.assertRaises(backend.BackendError):
            usage.retry_delivery(self.session, [rows[0]["event_id"]])

    def test_notification_retry_does_not_regenerate(self):
        self.github_status = 403
        self.submit()
        event = self.rows()[0]
        self.assertEqual(event["delivery"], "failed")
        self.github_status = 201
        usage.retry_delivery(self.session, [event["event_id"]])
        usage.retry_delivery(self.session, [event["event_id"]])
        self.assertEqual(self.rows()[0]["delivery"], "sent")
        self.assertEqual(len(self.comments), 2)
        self.assertEqual(self.post_count, 1)

    def test_ambiguous_provider_and_github_timeouts(self):
        self.github_status = self.submit_status = None
        self.submit()
        row = self.rows()[0]
        self.assertEqual(row["outcome"], "Unconfirmed")
        self.assertIsNone(row["estimated_credits"])
        usage.retry_delivery(self.session, [row["event_id"]])
        self.assertEqual(row["delivery"], "unconfirmed")
        self.assertEqual(len(self.comments), 1)
        self.assertEqual(self.post_count, 1)

    def test_local_rejection_and_provider_rejection(self):
        self.submit(key="")
        self.assertEqual(self.rows(), [])
        stamp = jobs.read_job(self.session, self.project).update_time
        self.submit_status = 402
        jobs.submit(self.session, self.project, stamp, self.secret_prompt, 10,
                    (self.secret_prompt, "Calm", "Ambience", 10), "provider-test-key")
        self.assertEqual(self.rows()[0]["estimated_credits"], 0)
        self.assertEqual(len(self.comments), 1)

    def test_reporting_window_includes_both_utc_dates(self):
        today = datetime.now(timezone.utc)
        for offset in (0, 6, 7):
            when = today - timedelta(days=offset)
            self.db.collection(usage.EVENTS).document().set({
                "timestamp": when, "day": when.date().isoformat(), "project_id": self.project, "owner_id": self.uid,
                "attempt_id": f"sample-{offset}", "operation": "Submission", "outcome": "Accepted",
                "estimated_credits": None, "duration": 10, "delivery": "sent",
            })
        start = (today - timedelta(days=6)).date().isoformat()
        rows = usage.usage_report(self.session, today.date().isoformat(), start_day=start)
        self.assertEqual([row["day"] for row in rows if row["project_id"] == self.project],
                         [today.date().isoformat(), start])

    def test_dashboard_renders_and_changes_date_without_network_calls(self):
        self.submit()
        app = AppTest.from_string("""
import streamlit as st
from admin_generation_ui import show_api_usage
show_api_usage(st.session_state["session"])
""")
        app.session_state["session"] = self.session
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Submission calls", [metric.label for metric in app.metric])
        self.assertEqual(len(app.dataframe), 1)
        app.selectbox(key="provider_usage_window").select(7).run()
        app.selectbox(key="provider_usage_project").select(self.project).run()
        app.radio(key="usage_chart_measure").set_value("Estimated credits").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value["Project"].tolist(), [self.project])
        app.date_input[0].set_value(datetime.now(timezone.utc).date() - timedelta(days=365)).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe), 0)
        self.assertEqual(self.post_count, 1)
        self.assertEqual(len(self.comments), 1)
