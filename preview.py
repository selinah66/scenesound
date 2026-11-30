"""Build same-length MP4 previews from footage and a separate soundtrack."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path


class PreviewError(RuntimeError):
    """A useful, user-facing error while inspecting or rendering media."""


def _run(command: list[str], *, timeout: int, action: str):
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise PreviewError(f"{action} timed out. Try a shorter or smaller clip.") from None
    except OSError:
        raise PreviewError(
            f"{action} could not start. Check that FFmpeg and FFprobe are installed."
        ) from None
    if result.returncode:
        raise PreviewError(f"{action} failed. Check that the uploaded media plays correctly.")
    return result


def _positive_duration(value, label: str) -> float:
    if isinstance(value, bool):
        raise PreviewError(f"{label} must be a finite positive number.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise PreviewError(f"{label} must be a finite positive number.") from None
    if not math.isfinite(number) or number <= 0:
        raise PreviewError(f"{label} must be a finite positive number.")
    return number


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise PreviewError("FFprobe is required. Install FFmpeg and ensure ffprobe is on PATH.")
    result = _run(
        [ffprobe, "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", "V:0", "-show_entries", "stream=duration:format=duration",
         "-of", "json", str(path)],
        timeout=30, action="Reading the video",
    )
    try:
        metadata = json.loads(result.stdout)
        streams = metadata.get("streams", [])
        if not streams:
            raise PreviewError("Choose a file containing a playable video track.")
        duration = streams[0].get("duration")
        if duration in (None, "N/A"):
            duration = metadata.get("format", {}).get("duration")
    except (ValueError, TypeError, AttributeError, IndexError):
        raise PreviewError("Could not read the uploaded video's duration.") from None
    return _positive_duration(duration, "Video duration")


def probe_video_duration(video_bytes: bytes) -> float:
    """Inspect an upload before generating or assembling its soundtrack."""
    if not video_bytes:
        raise PreviewError("Upload a video first.")
    try:
        with tempfile.TemporaryDirectory(prefix="scenesound-probe-") as folder:
            path = Path(folder) / "footage"
            path.write_bytes(video_bytes)
            return _probe_duration(path)
    except OSError:
        raise PreviewError("Could not read the upload in temporary storage. Try again.") from None


def create_preview(video_bytes: bytes, audio_bytes: bytes,
                   duration_seconds: float | None = None) -> bytes:
    """Replace source audio, trim the picture, and pad/trim audio to match."""
    if not video_bytes:
        raise PreviewError("Upload a video before creating a preview.")
    if not audio_bytes:
        raise PreviewError("Generate or upload a soundtrack before creating a preview.")
    requested = None if duration_seconds is None else _positive_duration(
        duration_seconds, "Preview duration"
    )
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise PreviewError("FFmpeg is required. Install FFmpeg and ensure ffmpeg is on PATH.")
    try:
        with tempfile.TemporaryDirectory(prefix="scenesound-preview-") as folder:
            work = Path(folder)
            video_path, audio_path = work / "footage", work / "soundtrack"
            output_path = work / "preview.mp4"
            video_path.write_bytes(video_bytes)
            audio_path.write_bytes(audio_bytes)
            source_duration = _probe_duration(video_path)
            target = source_duration if requested is None else requested
            if target > source_duration + 0.05:
                raise PreviewError(
                    f"The video is {source_duration:.1f} seconds long, shorter than "
                    f"the requested {target:.1f}-second preview. Choose a shorter duration."
                )
            target = min(target, source_duration)
            _run(
                [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                 "-protocol_whitelist", "file", "-i", str(video_path),
                 "-protocol_whitelist", "file", "-i", str(audio_path),
                 "-filter_complex",
                 f"[1:a:0]asetpts=PTS-STARTPTS,apad,atrim=duration={target:.6f}[soundtrack]",
                 "-map", "0:V:0", "-map", "[soundtrack]",
                 "-vf", "setpts=PTS-STARTPTS,pad=ceil(iw/2)*2:ceil(ih/2)*2",
                 "-t", f"{target:.6f}", "-c:v", "libx264", "-preset", "veryfast",
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                 "-movflags", "+faststart", "-f", "mp4", str(output_path)],
                timeout=180, action="Creating the preview",
            )
            if not output_path.exists() or not output_path.stat().st_size:
                raise PreviewError("FFmpeg returned an empty preview.")
            return output_path.read_bytes()
    except OSError:
        raise PreviewError("Could not save the preview in temporary storage. Try again.") from None
