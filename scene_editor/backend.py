"""Server-side adapter around the MVP's real Stable Audio provider.

Replayed component events are idempotent. Every completed take keeps the exact
request submitted to the provider, independently of later prompt edits.
"""
import base64
import copy
import re

import requests

from mvp.audio import StableAudioError, start_audio_generation, fetch_audio_result
from mvp.layers import QUALITIES
from mvp.mood import suggest_point


def check_stability_key(api_key):
    """Verify authentication with a read-only request. Discard the balance."""
    try:
        response = requests.get(
            "https://api.stability.ai/v1/user/balance",
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            timeout=(5, 10),
            allow_redirects=False,
        )
    except requests.RequestException:
        raise StableAudioError("Couldn’t reach Stability to check the key. Try again.") from None
    if response.status_code in (401, 403):
        raise StableAudioError("Stability rejected this key. Check the key in Generation setup.")
    if response.status_code != 200:
        raise StableAudioError(f"Stability couldn’t verify the key (HTTP {response.status_code}). Try again later.")


def validate_request(value):
    if not isinstance(value, dict):
        raise ValueError("Build a track prompt first.")
    result = copy.deepcopy(value)
    for field, limit in {"prompt": 10000, "scene": 10000, "name": 120,
                         "notes": 4000, "customMood": 1000, "mood": 1000}.items():
        text = result.get(field, "")
        if not isinstance(text, str) or len(text) > limit:
            raise ValueError(f"Keep {field} under {limit} characters.")
        result[field] = text
    if not result["prompt"].strip():
        raise ValueError("Enter a generation prompt.")
    if result.get("category") not in QUALITIES:
        raise ValueError("Choose Ambience, Action & Foley, or Music.")
    duration = result.get("duration")
    if type(duration) is not int or not 5 <= duration <= 20:
        raise ValueError("Choose a new take length from 5 to 20 seconds.")
    if type(result.get("level")) is not int or result["level"] not in (0, 1, 2):
        raise ValueError("Choose a valid track intensity.")
    return result


class EditorBackend:
    def __init__(self):
        self.jobs = {}
        self.responses = {}
        self.seen = set()

    def handle(self, event, api_key=""):
        if not isinstance(event, dict):
            return None
        event_id = event.get("id", "")
        if not isinstance(event_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", event_id):
            return None
        if event_id in self.responses:
            return self.responses[event_id]
        action = event.get("action")
        track_id = event.get("track_id", "")
        response = dict(id=event_id, action=action, track_id=track_id)
        if event_id in self.seen:
            response.update(status="error", message="This action was already handled. No new provider request was sent.")
            self.responses[event_id] = response
            return response
        self.seen.add(event_id)
        try:
            if action == "mood":
                scene = event.get("scene", "")
                if not isinstance(scene, str) or len(scene) > 10000:
                    raise ValueError("Keep the scene description under 10,000 characters.")
                response.update(status="mood", point=suggest_point(scene), scene=scene,
                                revision=event.get("revision"))
            else:
                if not isinstance(track_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", track_id):
                    raise ValueError("Select a valid track.")
                if action == "forget":
                    self.jobs.pop(track_id, None)
                    response.update(status="forgotten")
                elif action == "generate":
                    if not api_key:
                        raise ValueError("Configure a Stability API key in Generation setup first.")
                    job = self.jobs.get(track_id)
                    if not job:
                        request = validate_request(event.get("request"))
                        generation_id = start_audio_generation(request["prompt"], request["duration"], api_key)
                        job = dict(generation_id=generation_id, request=request)
                        self.jobs[track_id] = job
                    response.update(status="pending", **copy.deepcopy(job))
                elif action == "check":
                    if not api_key:
                        raise ValueError("Configure the same Stability API key used to submit this request.")
                    job = self.jobs.get(track_id)
                    if not job:
                        generation_id = event.get("generation_id", "")
                        if not isinstance(generation_id, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", generation_id):
                            raise ValueError("No pending provider job was found for this track.")
                        job = dict(generation_id=generation_id,
                                   request=validate_request(event.get("request")))
                        self.jobs[track_id] = job
                    data = fetch_audio_result(job["generation_id"], api_key)
                    if data is None:
                        response.update(status="pending", **copy.deepcopy(job))
                    else:
                        response.update(status="audio", mime="audio/mpeg",
                                        data=base64.b64encode(data).decode("ascii"),
                                        **copy.deepcopy(job))
                        self.jobs.pop(track_id, None)
                else:
                    raise ValueError("Unknown editor action.")
        except (ValueError, StableAudioError) as error:
            response.update(status="error", message=str(error))
        self.responses[event_id] = response
        while len(self.responses) > 8:
            self.responses.pop(next(iter(self.responses)))
        return response
