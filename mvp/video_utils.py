"""Lightweight pure-Python video metadata inspection for uploaded clips."""

from __future__ import annotations

import struct
from pathlib import Path

MAX_INLINE_PREVIEW_BYTES = 25 * 1024 * 1024  # 25 MB cap for HTML5 base64 synced preview

_VIDEO_MIME_MAP = {
    "MP4": "video/mp4",
    "MOV": "video/quicktime",
    "M4V": "video/x-m4v",
}


def detect_video_mime(filename: str, uploaded_type: str | None = None) -> str:
    """Return an appropriate MIME type for supported uploaded video formats."""
    ext = Path(filename).suffix.lstrip(".").upper()
    if ext in _VIDEO_MIME_MAP:
        return _VIDEO_MIME_MAP[ext]
    cleaned = str(uploaded_type or "").strip().lower()
    if cleaned.startswith("video/"):
        return cleaned
    return "video/mp4"


def parse_mp4_duration_seconds(data: bytes) -> float | None:
    """Parse duration in seconds from an MP4/MOV 'mvhd' atom when present."""
    idx = data.find(b"mvhd")
    if idx == -1 or idx + 24 > len(data):
        return None
    version = data[idx + 4]
    try:
        if version == 0 and idx + 24 <= len(data):
            timescale, duration = struct.unpack(">II", data[idx + 16 : idx + 24])
        elif version == 1 and idx + 36 <= len(data):
            timescale, duration = struct.unpack(">IQ", data[idx + 24 : idx + 36])
        else:
            return None
    except struct.error:
        return None

    if timescale <= 0 or duration <= 0:
        return None
    seconds = duration / timescale
    return round(seconds, 1) if seconds > 0 else None


def inspect_video_bytes(
    filename: str,
    data: bytes,
    *,
    uploaded_type: str | None = None,
) -> dict:
    """Return displayable metadata for an uploaded video without external dependencies."""
    ext = Path(filename).suffix.lstrip(".").upper() or "VIDEO"
    size_bytes = len(data)
    size_mb = round(size_bytes / (1024 * 1024), 2)
    duration = parse_mp4_duration_seconds(data) if ext in {"MP4", "MOV", "M4V"} else None

    return {
        "filename": filename,
        "format": ext,
        "mime_type": detect_video_mime(filename, uploaded_type),
        "size_bytes": size_bytes,
        "size_mb": size_mb,
        "duration_seconds": duration,
        "inline_sync_supported": size_bytes <= MAX_INLINE_PREVIEW_BYTES,
    }
