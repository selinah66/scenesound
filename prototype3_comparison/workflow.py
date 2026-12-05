"""Comparison state, sound directions, and explicit generation actions."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from mvp_elements.audio import StableAudioError, fetch_audio_result, start_audio_generation
from mvp_elements.prompts import build_prompt

STYLES = {
    "Instrumental music": {
        "Warm piano": "Expressive piano with warm supporting textures and space for the scene to breathe.",
        "Cinematic strings": "Layered cinematic strings with controlled dynamics and a clear emotional arc.",
        "Dreamy electronic": "Airy synthesizers, soft evolving textures, and a spacious electronic sound.",
        "Minimal pulse": "A restrained rhythmic pulse with sparse melodic detail, leaving room for dialogue.",
        "Acoustic textures": "Organic plucked strings and delicate acoustic textures with a natural sound.",
    },
    "Ambience": {
        "Natural environment": "A coherent natural environment using only the sounds appropriate to the written scene.",
        "City atmosphere": "An urban soundscape with depth and distance, following the setting and exclusions in the scene.",
        "Interior room tone": "Subtle interior room tone and environmental detail appropriate to the scene.",
        "Weather and wind": "Layered weather and wind textures, limited to the weather requested in the scene.",
        "Quiet and spacious": "Sparse environmental detail, a low noise floor, and a strong sense of space.",
    },
    "Sound effect": {
        "Natural and realistic": "A focused, believable real-world sound effect matching the action described.",
        "Close and detailed": "An intimate, detailed recording perspective on the requested action or object.",
        "Distant and spacious": "The requested sound heard from a distance, with space and natural reflections.",
        "Stylized cinematic": "A designed cinematic interpretation of the requested effect without unrelated sounds.",
        "Soft and restrained": "A subtle, restrained version of the requested effect with gentle dynamics.",
    },
}
CUSTOM_STYLE = "Custom sound direction"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blank_version() -> dict:
    return {"generation_id": None, "pending_request": None, "status": "not started",
            "saved_audio": None, "generated_audio": None, "prompt": "",
            "draft_signature": None, "auto_prompt": None, "error": None,
            "poll_started": None, "poll_paused": False,
            "preview_bytes": None, "preview_signature": None,
            "preview_attempt": None, "preview_error": None}


def initialize_versions(session) -> dict:
    versions = session.setdefault("comparison_versions", {"A": blank_version(), "B": blank_version()})
    for label in ("A", "B"):
        state = versions.setdefault(label, blank_version())
        for key, value in blank_version().items():
            state.setdefault(key, value)
        if state.get("audio_bytes") and not (state["saved_audio"] or state["generated_audio"]):
            generated = state.get("audio_source") == "Stable Audio"
            state["generated_audio" if generated else "saved_audio"] = {
                "data": state["audio_bytes"], "mime": "audio/mpeg" if generated else None,
                "extension": ".mp3" if generated else ".bin", "filename": "previous-session-audio",
                "source": "Stable Audio" if generated else "saved upload", "request": None}
        # Treat prompts from older releases as user-owned, not disposable defaults.
        session.setdefault(f"comparison_prompt_{label}", state["prompt"])
    return versions


def upload_asset(upload) -> dict:
    extension = Path(upload.name).suffix.lower()
    mime = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
            ".aac": "audio/aac", ".ogg": "audio/ogg"}.get(extension, "application/octet-stream")
    return {"data": upload.getvalue(), "mime": mime, "extension": extension or ".bin",
            "filename": upload.name, "source": "saved upload", "request": None}


def draft_prompt(scene, mood, audio_type, duration, direction) -> str:
    if not scene.strip():
        return ""
    draft = build_prompt(scene, mood, audio_type, duration, [])
    closing = ("Keep instrumental music separate from literal environmental sound effects. "
               "No vocals, dialogue, or sudden loud hits unless explicitly requested in the scene.") if audio_type == "Instrumental music" else "Preserve all stated exclusions."
    return f"{draft}\nSound direction: {direction}\n{closing}"


def prepare_prompt(state, session, label, signature, direction, *, rebuild=False) -> tuple[str, bool]:
    key = f"comparison_prompt_{label}"
    current = session.get(key, state["prompt"])
    initial = state["draft_signature"] is None and not current
    untouched = state["auto_prompt"] is not None and current == state["auto_prompt"]
    if rebuild or initial or (state["draft_signature"] != signature and (untouched or not current)):
        scene, mood, audio_type, duration, _ = signature
        current = draft_prompt(scene, mood, audio_type, duration, direction)
        state["draft_signature"] = signature
        state["auto_prompt"] = current
        session[key] = current
    state["prompt"] = current
    return current, state["draft_signature"] != signature


def track_title(label: str, asset: dict | None) -> str:
    if not asset:
        return f"Version {label}"
    request = asset.get("request") or {}
    if request.get("style"):
        return f"{label} · {request['style']}"
    if asset.get("source") == "bundled demo audio":
        return f"{label} · Saved demo soundtrack"
    return f"{label} · {asset.get('filename', 'Saved soundtrack')}"


def submit_generation(state, prompt, duration, api_key, signature, style):
    """Only called by an explicit Generate button; never retries a submission."""
    if state["generation_id"]:
        raise ValueError("This version is already being created.")
    job = start_audio_generation(prompt, duration, api_key)
    state.update(generation_id=job,
                 pending_request={"prompt": prompt, "style": style, "duration": duration, "signature": signature},
                 status="creating", error=None, poll_started=time.monotonic(), poll_paused=False)


def check_generation(state, api_key, *, restart=False, clock=None):
    """Check one existing job. Return True when the whole page should refresh."""
    if not state["generation_id"]:
        return False
    now = time.monotonic() if clock is None else clock
    if restart:
        state.update(poll_started=now, poll_paused=False, error=None)
    if state["poll_paused"]:
        return False
    if state["poll_started"] is None:
        state["poll_started"] = now
    if now - state["poll_started"] >= 120:
        state.update(poll_paused=True, status="still processing",
                     error="This is taking longer than expected. Check again when you are ready; your request is kept.")
        return True
    try:
        audio = fetch_audio_result(state["generation_id"], api_key, timeout=(5, 15))
    except (StableAudioError, ValueError) as error:
        state.update(poll_paused=True, status="check paused", error=str(error))
        return True
    if audio is None:
        state.update(status="creating", error=None)
        return False
    state["generated_audio"] = {
        "data": audio, "mime": "audio/mpeg", "extension": ".mp3", "filename": "generated_soundtrack.mp3",
        "source": "Stable Audio", "request": state["pending_request"], "generation_id": state["generation_id"]}
    state.update(generation_id=None, pending_request=None, status="ready", error=None,
                 poll_started=None, poll_paused=False,
                 preview_bytes=None, preview_signature=None, preview_attempt=None, preview_error=None)
    return True


def load_demo(session, versions, examples: Path):
    # Read all files before replacing any existing saved track.
    video = (examples / "demo_video.mp4").read_bytes()
    tracks = {label: (examples / f"demo_audio_{label}.m4a").read_bytes() for label in ("A", "B")}
    if not video or not all(tracks.values()):
        raise ValueError("Demo files are empty.")
    session["comparison_demo_video"] = video
    session["comparison_upload_epoch"] = session.get("comparison_upload_epoch", 0) + 1
    session["comparison_audio_mode"] = "Saved audio (no credits)"
    for label in ("A", "B"):
        versions[label]["saved_audio"] = {"data": tracks[label], "mime": "audio/mp4", "extension": ".m4a",
            "filename": f"demo_audio_{label}.m4a", "source": "bundled demo audio", "request": None}
        versions[label].update(preview_bytes=None, preview_signature=None, preview_attempt=None, preview_error=None)
