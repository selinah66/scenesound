"""Exercise real loopback HTTP probes and notification delivery with disposable endpoints."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from threading import Thread
from unittest.mock import patch



@contextmanager
def local_server(handler):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def local_alert_receiver():
    received = []
    responses = {"/_stcore/health": b"ok", "/auth/health": b'{"ok":true}', "/health": b'{"ok":true}'}

    class Receiver(BaseHTTPRequestHandler):
        def do_GET(self):
            body = responses.get(self.path, b"missing")
            self.send_response(503 if body is None else 200)
            self.end_headers()
            self.wfile.write(body or b"")

        def do_POST(self):
            assert self.path == "/alerts"
            received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    with local_server(Receiver) as origin:
        with patch.dict("os.environ", {"SCENESOUND_ALERT_WEBHOOK_URL": origin + "/alerts"}):
            yield origin, responses, received


class RenderHealthIssueTest(unittest.TestCase):
    def test_outage_creates_one_issue_then_recovery_closes_it(self):
        issues = []
        endpoint = "/repos/test-team/test-project/issues"

        class GitHub(BaseHTTPRequestHandler):
            def respond(self, status, data):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def payload(self):
                return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

            def do_GET(self):
                if self.path != endpoint + "?state=open&creator=github-actions%5Bbot%5D&per_page=100&page=1":
                    return self.respond(404, {})
                if self.headers.get("Authorization") != "Bearer local-test-token":
                    return self.respond(403, {})
                self.respond(200, [issue for issue in issues if issue["state"] == "open"])

            def do_POST(self):
                if self.path != endpoint:
                    return self.respond(404, {})
                issue = dict(self.payload(), number=len(issues) + 1, state="open")
                issues.append(issue)
                self.respond(201, issue)

            def do_PATCH(self):
                if self.path != endpoint + "/1":
                    return self.respond(404, {})
                issues[0].update(self.payload())
                self.respond(200, issues[0])

            def log_message(self, *args):
                pass

        with local_server(GitHub) as api_url, local_alert_receiver() as (origin, responses, hooks):
            env = dict(os.environ, GH_TOKEN="local-test-token", GITHUB_REPOSITORY="test-team/test-project",
                       GITHUB_API_URL=api_url, GITHUB_SERVER_URL="https://github.test",
                       GITHUB_RUN_ID="123", SCENESOUND_ALERT_MENTIONS="test-teammate")

            def check(expected_status, expected_output):
                result = subprocess.run(
                    [sys.executable, "-m", "tools.check_live_health", origin, "--worker-url", origin, "--github-issues"],
                    cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, expected_status, result.stderr)
                self.assertIn(expected_output, result.stdout + result.stderr)

            check(0, "Preview worker: PASS")
            self.assertEqual(issues, [])
            responses["/health"] = None  # Controlled HTTP 503 on the worker only
            check(1, "Opened Render health issue #1")
            check(1, "Render health issue #1 remains open")
            self.assertEqual(len(issues), 1)
            self.assertIn("Failed checks: Preview worker.", issues[0]["body"])
            self.assertIn("@test-teammate", issues[0]["body"])
            self.assertIn("test-project/actions/runs/123", issues[0]["body"])
            responses["/health"] = b'{"ok":true}'
            check(0, "Closed Render health issue #1")
            self.assertEqual(issues[0]["state"], "closed")
            self.assertEqual(hooks, [])
            env["GH_TOKEN"] = "invalid-test-token"
            check(1, "403")
