"""Headless FFmpeg media worker service called only by the SceneSound web service.

Users never visit this service directly; requests are authenticated with
X-Worker-Secret and verified against an active Firestore preview_cache lease.
"""
from __future__ import annotations

import base64
import gc
import os
import secrets

from operations_alerts import notify
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from firebase_admin import firestore
from google.api_core.exceptions import GoogleAPICallError
from pydantic import BaseModel

from cloud_storage import CloudStorageError, load_media_for_owner, save_video_for_owner
from firebase_backend import _clients
from scene_preview import PreviewError, create_preview

app = FastAPI(title="SceneSound Media Worker", docs_url=None, redoc_url=None)


class RenderPreviewRequest(BaseModel):
    owner_id: str
    project_id: str
    cache_key: str
    lease_id: str
    duration: float
    volume: float
    fade: float
    keep_original: bool
    original_volume: float
    source: str
    prompt: str = ""
    audio_b64: str
    video_media_id: str | None = None
    video_b64: str | None = None


def _verify_secret(provided: str | None) -> None:
    expected = os.environ.get("WORKER_SHARED_SECRET", "")
    if not expected or not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=403, detail="Forbidden")


def _process_preview(payload: RenderPreviewRequest) -> None:
    _, db = _clients()
    ref = (
        db.collection("projects")
        .document(payload.project_id)
        .collection("preview_cache")
        .document(payload.cache_key)
    )
    snapshot = ref.get()
    record = snapshot.to_dict() if snapshot.exists else None
    if (
        not isinstance(record, dict)
        or record.get("lease_id") != payload.lease_id
        or record.get("owner_id") != payload.owner_id
        or record.get("project_id") != payload.project_id
    ):
        return

    guard = db.write_option(last_update_time=snapshot.update_time)
    video_bytes = None
    audio_bytes = None
    combined = None
    try:
        audio_bytes = base64.b64decode(payload.audio_b64)
        if payload.video_media_id:
            media = load_media_for_owner(
                payload.owner_id, payload.project_id, payload.video_media_id
            )
            video_bytes = media["data"]
        elif payload.video_b64:
            video_bytes = base64.b64decode(payload.video_b64)
        else:
            raise PreviewError("Missing video source for preview worker.")

        combined = create_preview(
            video_bytes,
            audio_bytes,
            payload.duration,
            soundtrack_volume=payload.volume,
            fade_out=payload.fade,
            keep_source_audio=payload.keep_original,
            source_volume=payload.original_volume,
        )
        video_bytes = None
        audio_bytes = None
        gc.collect()

        media_id = save_video_for_owner(
            payload.owner_id,
            payload.project_id,
            combined,
            filename=f"scenesound_{payload.source}_preview.mp4",
            source="sample_preview" if payload.source == "test" else "generated_preview",
            prompt=payload.prompt,
        )
        combined = None
        gc.collect()

        ref.update(
            {
                "media_id": media_id,
                "lease_until": firestore.DELETE_FIELD,
                "lease_id": firestore.DELETE_FIELD,
                "error": firestore.DELETE_FIELD,
            },
            option=guard,
        )
    except (PreviewError, CloudStorageError, ValueError) as error:
        notify("SceneSound preview worker: media processing failed.")
        try:
            ref.update(
                {
                    "error": str(error),
                    "lease_until": firestore.DELETE_FIELD,
                    "lease_id": firestore.DELETE_FIELD,
                },
                option=guard,
            )
        except GoogleAPICallError:
            pass
    except Exception:
        notify("SceneSound preview worker: unexpected render failure.")
        try:
            ref.update(
                {
                    "error": "Video preview processing failed in worker.",
                    "lease_until": firestore.DELETE_FIELD,
                    "lease_id": firestore.DELETE_FIELD,
                },
                option=guard,
            )
        except GoogleAPICallError:
            pass
    finally:
        video_bytes = None
        audio_bytes = None
        combined = None
        gc.collect()


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/render-preview", status_code=202)
def render_preview(
    payload: RenderPreviewRequest,
    background_tasks: BackgroundTasks,
    x_worker_secret: str | None = Header(default=None),
) -> JSONResponse:
    _verify_secret(x_worker_secret)
    if not payload.video_media_id and not payload.video_b64:
        raise HTTPException(status_code=400, detail="Video reference or payload required.")

    _, db = _clients()
    ref = (
        db.collection("projects")
        .document(payload.project_id)
        .collection("preview_cache")
        .document(payload.cache_key)
    )
    snapshot = ref.get()
    record = snapshot.to_dict() if snapshot.exists else None
    if (
        not isinstance(record, dict)
        or record.get("lease_id") != payload.lease_id
        or record.get("owner_id") != payload.owner_id
        or record.get("project_id") != payload.project_id
    ):
        raise HTTPException(status_code=409, detail="Preview lease is no longer active.")

    background_tasks.add_task(_process_preview, payload)
    return JSONResponse({"accepted": True}, status_code=202)
