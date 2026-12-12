"""Local movie previews with volume, fade, and optional source-audio mixing."""
from __future__ import annotations

import gc
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path


class PreviewError(RuntimeError):
    """A useful error while inspecting or rendering media."""


def _safe_stderr(stderr: str) -> str:
    lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
    if not lines:
        return ""
    last = lines[-1]
    if "/" in last or "\\" in last:
        return ""
    return last[:160]


def _run(command: list[str], *, timeout: int, action: str):
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise PreviewError(f"{action} timed out. Try a shorter or smaller clip.") from None
    except OSError:
        raise PreviewError(f"{action} could not start. Check that FFmpeg and FFprobe are installed.") from None
    if result.returncode:
        if result.returncode < 0:
            raise PreviewError(f"{action} was stopped by the server (likely out of memory). Try a smaller or shorter video.")
        detail = _safe_stderr(result.stderr)
        suffix = f" ({detail})" if detail else ""
        raise PreviewError(f"{action} failed. Check that the uploaded media plays correctly.{suffix}")
    return result


def _number(value, label, *, minimum=0, maximum=None):
    try:
        if isinstance(value, bool):
            raise ValueError
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        raise PreviewError(f"{label} must be a valid number.") from None
    if not math.isfinite(number) or number < minimum or (maximum is not None and number > maximum):
        raise PreviewError(f"{label} is outside the allowed range.")
    return number


def _probe_details(path: Path):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise PreviewError("FFprobe is required. Install FFmpeg and ensure ffprobe is on PATH.")
    result = _run([ffprobe, "-v", "error", "-protocol_whitelist", "file",
                   "-show_entries", "stream=codec_type,codec_name,pix_fmt,width,height,start_time,duration:stream_disposition=attached_pic:format=duration",
                   "-of", "json", str(path)], timeout=30, action="Reading the video")
    try:
        metadata = json.loads(result.stdout)
        streams = metadata.get("streams", [])
        videos = [s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")]
        if not videos:
            raise PreviewError("Choose a file containing a playable video track.")
        video = videos[0]
        duration = video.get("duration")
        if duration in (None, "N/A"):
            duration = metadata.get("format", {}).get("duration")
        length = _number(duration, "Video duration", minimum=0.000001)
        try:
            start_time = float(video.get("start_time") or 0.0)
        except (ValueError, TypeError):
            start_time = 1.0
        return {
            "duration": length,
            "has_audio": any(s.get("codec_type") == "audio" for s in streams),
            "codec_name": str(video.get("codec_name") or "").lower(),
            "pix_fmt": str(video.get("pix_fmt") or "").lower(),
            "width": int(video.get("width") or 0),
            "height": int(video.get("height") or 0),
            "start_time": start_time,
        }
    except (ValueError, TypeError, AttributeError, IndexError):
        raise PreviewError("Could not read the uploaded video's duration.") from None


def _probe(path: Path):
    details = _probe_details(path)
    return {"duration": details["duration"], "has_audio": details["has_audio"]}


def _can_stream_copy(details: dict) -> bool:
    width = details.get("width", 0)
    height = details.get("height", 0)
    start_time = details.get("start_time", 1.0)
    return (
        details.get("codec_name") == "h264"
        and details.get("pix_fmt") == "yuv420p"
        and width > 0 and width % 2 == 0
        and height > 0 and height % 2 == 0
        and math.isfinite(start_time) and abs(start_time) <= 0.05
    )


def probe_video_metadata(video_bytes: bytes) -> dict:
    if not video_bytes:
        raise PreviewError("Upload a video first.")
    try:
        with tempfile.TemporaryDirectory(prefix="scenesound-probe-") as folder:
            path = Path(folder) / "footage"
            path.write_bytes(video_bytes)
            return _probe(path)
    except OSError:
        raise PreviewError("Could not read the upload in temporary storage. Try again.") from None


def probe_video_duration(video_bytes: bytes) -> float:
    """Keep the previous helper's public function available."""
    return probe_video_metadata(video_bytes)["duration"]


def create_preview(video_bytes: bytes, audio_bytes: bytes, duration_seconds=None, *,
                   soundtrack_volume=1.0, fade_out=0.0, keep_source_audio=False,
                   source_volume=1.0) -> bytes:
    if not video_bytes or not audio_bytes:
        raise PreviewError("Add a video and soundtrack before creating a preview.")
    requested = None if duration_seconds is None else _number(duration_seconds, "Preview duration", minimum=0.000001)
    gain = _number(soundtrack_volume, "Soundtrack volume", maximum=1)
    source_gain = _number(source_volume, "Original audio volume", maximum=1)
    fade = _number(fade_out, "Ending fade", maximum=30)
    if not isinstance(keep_source_audio, bool):
        raise PreviewError("Choose whether to keep the original audio.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise PreviewError("FFmpeg is required. Install FFmpeg and ensure ffmpeg is on PATH.")
    try:
        with tempfile.TemporaryDirectory(prefix="scenesound-preview-") as folder:
            work = Path(folder)
            video_path, audio_path, output = work / "footage", work / "soundtrack", work / "preview.mp4"
            video_path.write_bytes(video_bytes)
            audio_path.write_bytes(audio_bytes)
            info = _probe_details(video_path)
            target = info["duration"] if requested is None else requested
            if target > info["duration"] + 0.05:
                raise PreviewError("The requested preview is longer than the video. Choose a shorter duration.")
            target = min(target, info["duration"])
            if fade > target:
                raise PreviewError("The ending fade cannot be longer than the preview.")
            chain = f"[1:a:0]asetpts=PTS-STARTPTS,apad,atrim=duration={target:.6f},volume={gain:.6f}"
            if fade:
                chain += f",afade=t=out:st={target-fade:.6f}:d={fade:.6f}"
            chain += "[soundtrack]"
            if keep_source_audio and info["has_audio"]:
                chain += (f";[0:a:0]asetpts=PTS-STARTPTS,apad,atrim=duration={target:.6f},"
                          f"volume={source_gain:.6f}[original];"
                          "[original][soundtrack]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,")
            else:
                chain += ";[soundtrack]"
            chain += "alimiter=limit=0.95:level=false:latency=true[output_audio]"
            base_cmd = [
                ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1",
                "-protocol_whitelist", "file", "-i", str(video_path),
                "-protocol_whitelist", "file", "-i", str(audio_path),
                "-filter_complex", chain, "-map", "0:V:0", "-map", "[output_audio]",
                "-t", f"{target:.6f}",
            ]
            audio_tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-f", "mp4", str(output)]

            used_copy = False
            if _can_stream_copy(info):
                try:
                    _run([*base_cmd, "-c:v", "copy", *audio_tail], timeout=120, action="Creating the preview")
                    if output.is_file() and output.stat().st_size:
                        if target >= info["duration"] - 0.1 or abs(_probe(output)["duration"] - target) <= 0.25:
                            used_copy = True
                except PreviewError:
                    output.unlink(missing_ok=True)

            if not used_copy:
                _run(
                    [*base_cmd,
                     "-vf", "setpts=PTS-STARTPTS,pad=ceil(iw/2)*2:ceil(ih/2)*2",
                     "-c:v", "libx264", "-preset", "ultrafast",
                     "-x264-params", "rc-lookahead=10:sync-lookahead=0:threads=1",
                     "-pix_fmt", "yuv420p",
                     *audio_tail],
                    timeout=180,
                    action="Creating the preview",
                )
            if not output.is_file() or not output.stat().st_size:
                raise PreviewError("FFmpeg returned an empty preview.")
            result_bytes = output.read_bytes()
            gc.collect()
            return result_bytes
    except OSError:
        raise PreviewError("Could not save the preview in temporary storage. Try again.") from None
