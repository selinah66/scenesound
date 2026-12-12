"""Deliver safe operational messages to a GitHub issue or a Slack-compatible webhook."""
from http.client import HTTPException
import json
import logging
import os
import re
from urllib.error import URLError
from urllib.request import Request, urlopen


def github_issue_destination(target, token):
    match = re.fullmatch(r"([\w.-]+/[\w.-]+)#([1-9]\d*)", target or "", re.ASCII)
    if match and token:
        return f"https://api.github.com/repos/{match[1]}/issues/{match[2]}/comments", token
    return None


def notify(message):
    logging.getLogger(__name__).warning("%s", message)
    target = os.getenv("SCENESOUND_ERROR_GITHUB_ISSUE")
    if target:
        import requests

        destination = github_issue_destination(target, os.getenv("SCENESOUND_USAGE_GITHUB_TOKEN"))
        if destination:
            url, token = destination
            try:
                response = requests.post(url, headers={"Authorization": f"Bearer {token}"},
                                         json={"body": message}, timeout=(3, 5), allow_redirects=False)
                if response.status_code == 201:
                    return True
            except requests.RequestException:
                pass
        logging.getLogger(__name__).warning("GitHub application alert delivery could not be confirmed")
        return False
    url = os.environ.get("SCENESOUND_ALERT_WEBHOOK_URL")
    if not url:
        logging.getLogger(__name__).warning("Alert webhook is not configured")
        return False
    try:
        request = Request(url, data=json.dumps({"text": message}).encode(),
                          headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=5) as response:
            return 200 <= response.status < 300
    except (URLError, OSError, ValueError, HTTPException):
        logging.getLogger(__name__).warning("Alert delivery failed")
        return False
