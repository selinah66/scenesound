"""Check all public Render services without signing in or generating audio."""
import argparse
from http.client import HTTPException
import json
import os
import time
from urllib.error import URLError
from urllib.request import urlopen

if not __package__:  # Also support python tools/check_live_health.py
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.render_health_issue import report


def healthy(url, *, json_response):
    try:
        with urlopen(url, timeout=30) as response:
            body = response.read(1024)
            if response.status != 200:
                return False
            if json_response:
                payload = json.loads(body)
                return isinstance(payload, dict) and payload.get("ok") is True
            return body.strip().lower() == b"ok"
    except (URLError, OSError, ValueError, HTTPException):
        return False


def run(app_url, worker_url, *, retry_delay=5, reporter=None):
    failed = []
    for name, base, path in (
        ("Streamlit", app_url, "/_stcore/health"),
        ("Auth gateway", app_url, "/auth/health"),
        ("Preview worker", worker_url, "/health"),
    ):
        if not base:
            print(f"{name}: FAIL (missing URL)", flush=True)
            failed.append(f"{name} (missing URL)")
            continue
        url = base.rstrip("/") + path
        ok = healthy(url, json_response=name != "Streamlit")
        if not ok:
            time.sleep(retry_delay)
            ok = healthy(url, json_response=name != "Streamlit")
        print(f"{name}: {'PASS' if ok else 'FAIL'}", flush=True)
        if not ok:
            failed.append(name)
    if reporter is not None:
        reporter(failed)
    return not failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--worker-url", default=os.getenv("SCENESOUND_WORKER_URL"))
    parser.add_argument("--github-issues", action="store_true", help="Open or resolve a GitHub health issue")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.url, args.worker_url, reporter=report if args.github_issues else None) else 1)
