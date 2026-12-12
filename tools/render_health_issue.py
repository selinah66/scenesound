"""Track a Render outage as one GitHub Issue until all probes recover."""
import json
import os
from urllib.request import Request, urlopen


MARKER = "<!-- scenesound-render-health -->"
TITLE = "SceneSound alert — Render health check failed"


def sync_issue(failed, *, api_url, repository, token, run_url, mentions=""):
    issues_url = f"{api_url}/repos/{repository}/issues"

    def request(method, suffix, payload=None):
        req = Request(
            issues_url + suffix,
            method=method,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json"},
            data=json.dumps(payload).encode() if payload is not None else None,
        )
        with urlopen(req, timeout=15) as response:
            return json.load(response)

    page = 1
    while True:
        issues = request("GET", f"?state=open&creator=github-actions%5Bbot%5D&per_page=100&page={page}")
        incident = next((issue for issue in issues if (issue.get("body") or "").startswith(MARKER)
                         and "pull_request" not in issue), None)
        if incident or len(issues) < 100:
            break
        page += 1

    if failed and not incident:
        recipients = " ".join("@" + name.lstrip("@") for name in mentions.replace(",", " ").split())
        body = f"{MARKER}\nFailed checks: {', '.join(failed)}.\n\n[View check run]({run_url})"
        if recipients:
            body += f"\n\n{recipients}"
        issue = request("POST", "", {"title": TITLE, "body": body})
        print(f"Opened Render health issue #{issue['number']}", flush=True)
    elif incident and not failed:
        request("PATCH", f"/{incident['number']}", {"state": "closed", "state_reason": "completed"})
        print(f"Recovered. Closed Render health issue #{incident['number']}", flush=True)
    elif incident:
        print(f"Render health issue #{incident['number']} remains open", flush=True)


def report(failed):
    repository = os.environ["GITHUB_REPOSITORY"]
    run_url = f"{os.environ['GITHUB_SERVER_URL']}/{repository}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    sync_issue(failed, api_url=os.environ["GITHUB_API_URL"], repository=repository,
               token=os.environ["GH_TOKEN"], run_url=run_url,
               mentions=os.getenv("SCENESOUND_ALERT_MENTIONS", ""))
