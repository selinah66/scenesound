"""Owner-checked media persistence for SceneSound's Firebase backend.

Put this file beside firebase_backend.py. Add storage_bucket inside the existing
[firebase] Streamlit Secrets section. The bucket must already exist, have billing
enabled, and remain private in its IAM policy and Firebase Storage Rules.

Public functions: save_audio, update_audio_metadata, save_video, list_media, load_media.
Files stay in Cloud Storage; metadata lives at projects/{project_id}/media/{id}.
No public links, download tokens, or signed URLs are created here.

This module adds backend functions only; it does not add Streamlit buttons.
It validates extensions/MIME labels/size, not complete media codec validity.
"""

from hashlib import sha256
import json
import math
import os
from pathlib import PurePosixPath
import re
from urllib.parse import quote

from firebase_admin import firestore, storage
from google.api_core.exceptions import AlreadyExists, PreconditionFailed
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_backend import BackendError, _clients, get_project
from audio_metadata import validate_metadata
from rate_limits import RateLimitExceeded, check_upload_rate_limit


class CloudStorageError(BackendError):
    """A message safe to show in the SceneSound interface."""


# Application limits, not Firebase service limits. Keep demo clips small.
MAX_AUDIO_BYTES = 25 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024
_FORMATS = {
    "audio/mpeg": ("audio", (".mp3",), MAX_AUDIO_BYTES),
    "audio/wav": ("audio", (".wav",), MAX_AUDIO_BYTES),
    "audio/ogg": ("audio", (".ogg",), MAX_AUDIO_BYTES),
    "audio/flac": ("audio", (".flac",), MAX_AUDIO_BYTES),
    "audio/mp4": ("audio", (".m4a",), MAX_AUDIO_BYTES),
    "video/mp4": ("video", (".mp4",), MAX_VIDEO_BYTES),
}
_ID = re.compile(r"[0-9a-f]{64}")


def _context(session, project_id):
    # get_project verifies the ID token, server session, and project ownership.
    # Never accept a user ID, object path, or bucket from a browser widget.
    try:
        project = get_project(session, project_id)
        app, db = _clients()
        return project["owner_id"], app, db
    except BackendError as error:
        raise CloudStorageError(str(error)) from None
    except Exception:
        raise CloudStorageError("Your project access could not be verified. Try again later.") from None


def _bucket(app):
    name = os.environ.get("FIREBASE_STORAGE_BUCKET")
    if name is None:
        import streamlit as st
        try:
            name = st.secrets["firebase"]["storage_bucket"]
        except Exception:
            name = None
    if not isinstance(name, str) or not name.strip():
        raise CloudStorageError("Add storage_bucket inside the existing [firebase] Secrets section.")
    name = name.strip()
    if not name or "/" in name or ":" in name or any(char.isspace() for char in name):
        raise CloudStorageError("Use the bucket name only, without gs://, https://, or a file path.")
    try:
        return storage.bucket(name, app=app)
    except Exception:
        raise CloudStorageError("Storage could not be initialized. Check the Firebase configuration.") from None


def _file_info(filename, mime):
    if not isinstance(mime, str) or mime not in _FORMATS:
        raise CloudStorageError("Use MP3, WAV, OGG, FLAC, M4A audio, or MP4 video.")
    if not isinstance(filename, str):
        raise CloudStorageError("Provide a file name with the correct extension.")
    # A display/download name must never become a caller-controlled object path.
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    kind, extensions, limit = _FORMATS[mime]
    if (not filename or len(filename) > 160
            or any(ord(char) < 32 or ord(char) == 127 for char in filename)
            or PurePosixPath(filename).suffix.lower() not in extensions):
        raise CloudStorageError("The file name must have an extension matching its audio/video format.")
    return filename, kind, limit


def _path(owner_id, project_id, media_id, filename):
    # Quote every identity segment, including custom Firebase UIDs.
    return (
        f"users/{quote(owner_id, safe='')}/projects/{quote(project_id, safe='')}/"
        f"media/{media_id}{PurePosixPath(filename).suffix.lower()}"
    )


def _media_ref(db, project_id, media_id):
    return db.collection("projects").document(project_id).collection("media").document(media_id)


def _validate_record(record, media_id, owner_id, project_id):
    if (not isinstance(media_id, str) or not _ID.fullmatch(media_id)
            or not isinstance(record, dict)
            or record.get("owner_id") != owner_id or record.get("project_id") != project_id):
        raise CloudStorageError("Saved media not found or access denied.")
    filename, kind, limit = _file_info(record.get("filename"), record.get("mime"))
    size = record.get("size_bytes")
    digest = record.get("sha256")
    if (filename != record["filename"] or record.get("kind") != kind
            or type(size) is not int or not 0 < size <= limit
            or not isinstance(digest, str) or not _ID.fullmatch(digest)
            or record.get("storage_path") != _path(owner_id, project_id, media_id, filename)):
        raise CloudStorageError("The saved media record is invalid. Ask the team to check it.")
    return record


def _save_for_owner(owner_id, app, db, project_id, data, filename, mime, prompt, duration, source):
    filename, kind, limit = _file_info(filename, mime)
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise CloudStorageError("There is no audio/video data to save.")
    if len(data) > limit:
        raise CloudStorageError(f"Use a {kind} file no larger than {limit // (1024 * 1024)} MB.")
    if not isinstance(prompt, str) or len(prompt) > 10000:
        raise CloudStorageError("Use a prompt of no more than 10,000 characters.")
    if not isinstance(source, str) or not 1 <= len(source.strip()) <= 40:
        raise CloudStorageError("Provide a short source label, such as generated, sample, or uploaded.")
    if duration is not None:
        if (type(duration) not in (int, float) or not math.isfinite(duration)
                or not 0 < duration <= 3600):
            raise CloudStorageError("Duration must be greater than zero and no more than 3,600 seconds.")
        duration = float(duration)
    data = bytes(data)
    record = {
        "schema_version": 1, "owner_id": owner_id, "project_id": project_id,
        "filename": filename, "kind": kind, "mime": mime, "size_bytes": len(data),
        "sha256": sha256(data).hexdigest(), "prompt": prompt,
        "duration": duration, "source": source.strip(),
    }
    # The same bytes and metadata produce the same ID within this project.
    # Retrying an interrupted save neither overwrites nor adds another version.
    media_id = sha256(json.dumps(record, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    record["storage_path"] = _path(owner_id, project_id, media_id, filename)
    blob = _bucket(app).blob(record["storage_path"])
    blob.cache_control = "private, no-store, max-age=0"
    blob.metadata = {"scenesound_sha256": record["sha256"]}
    try:
        blob.upload_from_string(
            data, content_type=mime, if_generation_match=0, timeout=60, retry=None,
        )
    except PreconditionFailed:
        try:
            blob.reload(timeout=20, retry=None)
            if (blob.size != len(data)
                    or (blob.metadata or {}).get("scenesound_sha256") != record["sha256"]):
                raise CloudStorageError("An existing storage object does not match this save. It was not overwritten.")
        except CloudStorageError:
            raise
        except Exception:
            raise CloudStorageError("The existing upload could not be checked. Retry this same save later.") from None
    except Exception:
        raise CloudStorageError(
            "Upload could not be confirmed. Check the bucket name, billing, and service-account "
            "Storage permissions. Retrying this same file and details is safe."
        ) from None
    try:
        _media_ref(db, project_id, media_id).create(
            {**record, "created_at": firestore.SERVER_TIMESTAMP}, timeout=20, retry=None,
        )
    except AlreadyExists:
        try:
            saved = _media_ref(db, project_id, media_id).get(timeout=20, retry=None).to_dict()
            if not saved or any(saved.get(key) != value for key, value in record.items()):
                raise CloudStorageError("The existing media record does not match this save.")
        except CloudStorageError:
            raise
        except Exception:
            raise CloudStorageError("The saved record could not be checked. Retry this same save later.") from None
    except Exception:
        # A timeout can happen after a successful write. Do not delete the upload:
        # the deterministic ID lets the same save safely reconcile both services.
        raise CloudStorageError(
            "The upload may be complete, but its project record could not be confirmed. "
            "Retry with the same file and details to finish saving."
        ) from None
    return media_id


def _save(session, project_id, data, filename, mime, prompt, duration, source):
    owner_id, app, db = _context(session, project_id)
    try:
        check_upload_rate_limit(owner_id)
    except RateLimitExceeded as error:
        raise CloudStorageError(str(error)) from None
    return _save_for_owner(owner_id, app, db, project_id, data, filename, mime, prompt, duration, source)


def save_video_for_owner(owner_id, project_id, video_bytes, filename="scenesound_preview.mp4", *,
                         prompt="", duration=None, source="preview"):
    """Save a worker-rendered MP4 after ownership and lease verification."""
    app, db = _clients()
    return _save_for_owner(owner_id, app, db, project_id, video_bytes, filename, "video/mp4", prompt, duration, source)


def save_audio(session, project_id, audio_bytes, filename="scenesound_generated.mp3", *,
               mime="audio/mpeg", prompt="", duration=None, source="generated", metadata=None):
    """Save audio and its request details; return its media ID. No AI API call."""
    if not isinstance(mime, str) or mime not in _FORMATS or _FORMATS[mime][0] != "audio":
        raise CloudStorageError("Choose a supported audio MIME type.")
    try:
        details = validate_metadata(metadata)
    except ValueError as error:
        raise CloudStorageError(str(error)) from None
    media_id = _save(session, project_id, audio_bytes, filename, mime, prompt, duration, source)
    if details:
        update_audio_metadata(session, project_id, media_id, details)
    return media_id


def update_audio_metadata(session, project_id, media_id, metadata):
    """Update allowed audio details after rechecking ownership; never upload bytes.

    Details are separate from the original content-addressed identity, so a name
    change keeps the same saved recording and private object path. If an update
    fails, retrying these same details is safe and does not generate audio.
    """
    owner_id, _, db = _context(session, project_id)
    if not isinstance(media_id, str) or not _ID.fullmatch(media_id):
        raise CloudStorageError("Saved media not found or access denied.")
    try:
        details = validate_metadata(metadata)
    except ValueError as error:
        raise CloudStorageError(str(error)) from None
    try:
        ref = _media_ref(db, project_id, media_id)
        saved = _validate_record(ref.get(timeout=20, retry=None).to_dict(), media_id, owner_id, project_id)
        if saved["kind"] != "audio":
            raise CloudStorageError("Choose a saved audio version to edit its details.")
        # Partial updates preserve fields not supplied by an older integration.
        changes = {field: value for field, value in details.items() if saved.get(field) != value}
        if changes:
            ref.update({**changes, "details_updated_at": firestore.SERVER_TIMESTAMP}, timeout=20, retry=None)
    except CloudStorageError:
        raise
    except Exception:
        raise CloudStorageError("Audio is saved, but its version details could not be confirmed. Retry the same save.") from None
    return media_id


def save_video(session, project_id, video_bytes, filename="scenesound_preview.mp4", *,
               prompt="", duration=None, source="preview"):
    """Save original MP4 footage or an exported preview; return its media ID."""
    return _save(session, project_id, video_bytes, filename, "video/mp4", prompt, duration, source)


def list_media(session, project_id, *, kind=None, limit=50):
    """List up to limit records. Optional kind is audio/video; no file downloads.

    This is a bounded first page, sorted by time within that page. It does not
    implement pagination or promise the globally newest records for large projects.
    """
    owner_id, _, db = _context(session, project_id)
    if kind not in (None, "audio", "video") or type(limit) is not int or not 1 <= limit <= 100:
        raise CloudStorageError("Use kind audio/video and a limit between 1 and 100.")
    query = db.collection("projects").document(project_id).collection("media")
    if kind is not None:
        query = query.where(filter=FieldFilter("kind", "==", kind))
    try:
        snapshots = list(query.limit(limit).stream(timeout=20, retry=None))
        records = [
            {**_validate_record(snapshot.to_dict(), snapshot.id, owner_id, project_id), "id": snapshot.id}
            for snapshot in snapshots
        ]
    except CloudStorageError:
        raise
    except Exception:
        raise CloudStorageError("Saved media could not be listed. Try again later.") from None
    records.sort(
        key=lambda item: item["created_at"].timestamp()
        if hasattr(item.get("created_at"), "timestamp") else 0, reverse=True,
    )
    return records


def _load_media_for_owner(owner_id, app, db, project_id, media_id):
    if not isinstance(media_id, str) or not _ID.fullmatch(media_id):
        raise CloudStorageError("Saved media not found or access denied.")
    try:
        snapshot = _media_ref(db, project_id, media_id).get(timeout=20, retry=None)
        record = _validate_record(snapshot.to_dict(), media_id, owner_id, project_id)
    except CloudStorageError:
        raise
    except Exception:
        raise CloudStorageError("The saved media record could not be loaded. Try again later.") from None
    blob = _bucket(app).blob(_path(owner_id, project_id, media_id, record["filename"]))
    try:
        blob.reload(timeout=20, retry=None)
        if blob.size != record["size_bytes"]:
            raise CloudStorageError("The stored file size does not match its project record.")
        data = blob.download_as_bytes(
            start=0, end=record["size_bytes"] - 1,
            if_generation_match=blob.generation, timeout=60, retry=None,
        )
    except CloudStorageError:
        raise
    except Exception:
        raise CloudStorageError("The media file could not be retrieved. Check Storage access and try again.") from None
    if len(data) != record["size_bytes"] or sha256(data).hexdigest() != record["sha256"]:
        raise CloudStorageError("The downloaded file did not match its saved checksum. Try again later.")
    return {**record, "id": media_id, "data": data}


def load_media_for_owner(owner_id, project_id, media_id):
    """Load saved media for a verified owner without requiring an HTTP session dict."""
    app, db = _clients()
    return _load_media_for_owner(owner_id, app, db, project_id, media_id)


def load_media(session, project_id, media_id):
    """Recheck project ownership, then return metadata plus the file's data bytes."""
    owner_id, app, db = _context(session, project_id)
    return _load_media_for_owner(owner_id, app, db, project_id, media_id)
