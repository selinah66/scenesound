"""Private, project-scoped reuse of FFmpeg outputs, including across fresh sessions."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from uuid import uuid4

from firebase_admin import firestore
from google.api_core.exceptions import GoogleAPICallError

from cloud_storage import CloudStorageError, load_media, save_video
from firebase_backend import BackendError, _clients, get_project
from scene_preview import create_preview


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


def build_project_preview(session, project_id, video, audio, duration, *, volume, fade,
                          keep_original, original_volume, source, prompt=""):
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
