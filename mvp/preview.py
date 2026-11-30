"""Create a local MP4 preview from the uploaded picture and selected audio."""

from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


import av


def build_preview(video: bytes, audio: bytes) -> bytes:
    """Replace source sound, padding or trimming the new track to the picture."""
    try:
        with av.open(BytesIO(video), format="mov", options={"enable_drefs": "0"}) as media:
            picture = next((stream for stream in media.streams.video
                            if not stream.disposition.attached_pic & stream.disposition), None)
            if picture is None or not picture.duration:
                raise ValueError("Choose an MP4 with a video track of known duration.")
            duration = float(picture.duration * picture.time_base)
    except av.FFmpegError as error:
        raise ValueError("Could not read the uploaded MP4.") from error

    with TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "clip.mp4").write_bytes(video)
        (work / "sound").write_bytes(audio)
        command = [
            "ffmpeg", "-nostdin", "-v", "error",
            "-protocol_whitelist", "file", "-f", "mov", "-i", "clip.mp4",
            "-protocol_whitelist", "file", "-f", "mp3", "-i", "sound",
            "-map", "0:V:0", "-map", "1:a:0",
            "-vf", "setpts=PTS-STARTPTS,pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-af", f"asetpts=PTS-STARTPTS,apad,atrim=duration={duration:.9f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", "preview.mp4",
        ]
        try:
            subprocess.run(command, cwd=work, capture_output=True, check=True, timeout=120)
        except FileNotFoundError as error:
            raise ValueError("Install FFmpeg on the app host to build a preview.") from error
        except subprocess.TimeoutExpired as error:
            raise ValueError("Preview timed out. Try a shorter or lower-resolution clip.") from error
        except subprocess.CalledProcessError as error:
            raise ValueError("Could not combine this clip and soundtrack. Check that both play separately.") from error
        return (work / "preview.mp4").read_bytes()
