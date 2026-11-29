"""Create a short MP4 preview using a video's picture and a separate soundtrack."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class PreviewError(RuntimeError):
    """A useful, user-facing error while creating a video preview."""


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise PreviewError("FFprobe is required. Install FFmpeg and make sure ffprobe is on PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False, timeout=30,
    )
    if result.returncode:
        detail = result.stderr.strip().splitlines()
        raise PreviewError("Could not read the uploaded video. Confirm it is a valid MP4 or MOV.")
    try:
        duration = float(result.stdout.strip())
    except (TypeError, ValueError):
        raise PreviewError("Could not determine the uploaded video's duration.") from None
    if duration <= 0:
        raise PreviewError("The uploaded video has no playable duration.")
    return duration


def create_preview(
    video_bytes: bytes, audio_bytes: bytes, duration_seconds: float | None = None
) -> bytes:
    """Return an MP4 with video from ``video_bytes`` and audio from ``audio_bytes``.

    The original video audio is excluded. If a target duration is supplied, the
    clip is trimmed to it and the soundtrack is padded or trimmed to match. The
    requested duration may not exceed the uploaded footage.
    """
    if not video_bytes:
        raise PreviewError("Upload a video before creating a preview.")
    if not audio_bytes:
        raise PreviewError("Generate or upload a soundtrack before creating a preview.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise PreviewError("FFmpeg is required. Install FFmpeg and make sure ffmpeg is on PATH.")

    with tempfile.TemporaryDirectory(prefix="scenesound-preview-") as temp_dir:
        work = Path(temp_dir)
        video_path = work / "source-video"
        audio_path = work / "source-audio"
        output_path = work / "preview.mp4"
        video_path.write_bytes(video_bytes)
        audio_path.write_bytes(audio_bytes)
        source_duration = _probe_duration(video_path)
        target = source_duration if duration_seconds is None else float(duration_seconds)
        if target <= 0:
            raise PreviewError("Preview duration must be positive.")
        if target > source_duration + 0.05:
            raise PreviewError(
                f"The uploaded video is {source_duration:.1f} seconds long, shorter than "
                f"the requested {target:.1f}-second preview. Choose a shorter duration."
            )

        command = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video_path), "-i", str(audio_path),
            "-filter_complex", f"[1:a:0]apad,atrim=duration={target:.3f}[soundtrack]",
            "-map", "0:v:0", "-map", "[soundtrack]",
            "-t", f"{target:.3f}", "-c:v", "libx264", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-f", "mp4", str(output_path),
        ]
        result = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=180,
        )
        if result.returncode or not output_path.exists():
            detail = result.stderr.strip().splitlines()
            message = detail[-1] if detail else "Unknown FFmpeg error."
            raise PreviewError(f"Could not create this preview: {message}")
        preview = output_path.read_bytes()
        if not preview:
            raise PreviewError("FFmpeg returned an empty preview.")
        return preview
