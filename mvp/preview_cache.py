"""Private, project-scoped reuse of FFmpeg outputs, including across fresh sessions."""
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import logging
import os
import time
from uuid import uuid4

from firebase_admin import firestore
from google.api_core.exceptions import GoogleAPICallError
import requests

from cloud_storage import CloudStorageError, load_media, save_video
from firebase_backend import BackendError, _clients, get_project
from scene_preview import PreviewError, create_preview

logger = logging.getLogger(__name__)
WORKER_WAIT_SECONDS = 190


def worker_url():
    raw = os.environ.get("SCENESOUND_WORKER_URL", "").strip().rstrip("/")
    return raw or None


def preview_key(video_digest, audio_digest, duration, volume, fade, keep_original, original_volume):
    settings = ["ffmpeg-v1", video_digest, audio_digest, duration, volume, fade,
                keep_original, original_volume if keep_original else 0]
    return sha256(json.dumps(settings, separators=(",", ":")).encode()).hexdigest()


@firestore.transactional
def _claim(transaction, ref, uid, project_id, lease_id):
    record = ref.get(transaction=transaction).to_dict() or {}
    if record.get("media_id"):
        return record["media_id"]
    now = datetime.now(timezone.utc)
    if record.get("lease_until", now) > now:
        raise BackendError("This preview is being built. Try opening it again shortly.")
    transaction.set(ref, {"owner_id": uid, "project_id": project_id,
                          "lease_id": lease_id, "lease_until": now + timedelta(minutes=6)})
    return None


def _render_via_worker(session, ref, guard, lease_id, owner_id, project_id, cache_key,
                       video, audio, duration, *, volume, fade, keep_original,
                       original_volume, source, prompt, video_media_id=None):
    url = worker_url()
    secret = os.environ.get("WORKER_SHARED_SECRET", "")
    payload = {
        "owner_id": owner_id,
        "project_id": project_id,
        "cache_key": cache_key,
        "lease_id": lease_id,
        "duration": float(duration),
        "volume": float(volume),
        "fade": float(fade),
        "keep_original": bool(keep_original),
        "original_volume": float(original_volume),
        "source": source,
        "prompt": prompt,
        "audio_b64": base64.b64encode(audio).decode("ascii"),
        "video_media_id": video_media_id,
        "video_b64": None if video_media_id else base64.b64encode(video).decode("ascii"),
    }
    retry_guidance = (
        "Reopen this preview with the same settings. "
        "If the worker stopped, retry after the six-minute reservation expires."
    )
    try:
        response = requests.post(
            f"{url}/render-preview",
            json=payload,
            headers={"X-Worker-Secret": secret},
            timeout=(15, 75),
        )
    except requests.RequestException:
        raise BackendError(f"Worker acceptance is unconfirmed. {retry_guidance}") from None
    if response.status_code not in (200, 202):
        logger.warning("Preview dispatch returned HTTP %s.", response.status_code)
        # Only these pre-dispatch rejections establish that no task was queued.
        if response.status_code not in (400, 401, 403, 404, 405, 409, 413, 422):
            raise BackendError(f"Worker acceptance is unconfirmed (HTTP {response.status_code}). {retry_guidance}")
        try:
            ref.delete(option=guard)
        except GoogleAPICallError:
            pass  # Another checker may already have replaced this reservation.
        raise BackendError(
            f"The preview worker rejected this job (HTTP {response.status_code}). Check worker configuration."
        )

    deadline = time.monotonic() + WORKER_WAIT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(1.0)
        snap = ref.get()
        current = snap.to_dict() if snap.exists else None
        if not isinstance(current, dict):
            raise BackendError("Preview build was interrupted. Try again.")
        if current.get("media_id"):
            return load_media(session, project_id, current["media_id"])["data"], True
        if current.get("error"):
            try:
                ref.delete(option=db_guard(ref, snap))
            except Exception:
                pass
            raise PreviewError(current["error"])
    raise PreviewError(f"The worker may still be rendering. {retry_guidance}")


def db_guard(ref, snap):
    return ref._client.write_option(last_update_time=snap.update_time)


def build_project_preview(session, project_id, video, audio, duration, *, volume, fade,
                          keep_original, original_volume, source, prompt="", video_media_id=None):
    project = get_project(session, project_id)
    _, db = _clients()
    key = preview_key(sha256(video).hexdigest(), sha256(audio).hexdigest(),
                      duration, volume, fade, keep_original, original_volume)
    ref = db.collection("projects").document(project_id).collection("preview_cache").document(key)
    lease_id = uuid4().hex
    media_id = _claim(db.transaction(), ref, project["owner_id"], project_id, lease_id)
    if media_id:
        return load_media(session, project_id, media_id)["data"], True
    reservation = ref.get()
    if (reservation.to_dict() or {}).get("lease_id") != lease_id:
        raise BackendError("Another session is preparing this preview. Check again shortly.")
    guard = db.write_option(last_update_time=reservation.update_time)
    if worker_url():
        # After dispatch, the worker owns the reservation. A web timeout must
        # leave it available for the worker to publish its finished media ID.
        return _render_via_worker(
            session, ref, guard, lease_id, project["owner_id"], project_id, key,
            video, audio, duration, volume=volume, fade=fade,
            keep_original=keep_original, original_volume=original_volume,
            source=source, prompt=prompt, video_media_id=video_media_id,
        )
    data = None
    try:
        data = create_preview(video, audio, duration, soundtrack_volume=volume, fade_out=fade,
                              keep_source_audio=keep_original, source_volume=original_volume)
        media_id = save_video(session, project_id, data, filename=f"scenesound_{source}_preview.mp4",
                              source="sample_preview" if source == "test" else "generated_preview", prompt=prompt)
        ref.update({"media_id": media_id, "lease_until": firestore.DELETE_FIELD, "lease_id": firestore.DELETE_FIELD}, option=guard)
    except Exception as error:
        # Only release our own reservation. Never erase a newer successful build.
        try:
            ref.delete(option=guard)
        except GoogleAPICallError:
            pass
        if isinstance(error, (CloudStorageError, GoogleAPICallError)) and data is not None:
            # Retain the existing local download and explicit save on a cache write failure.
            return data, False
        raise
    return data, True
