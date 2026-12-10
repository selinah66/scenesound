"""Non-destructive, local audio editing. No generation or storage clients."""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
import wave

import numpy as np

from scene_preview import create_preview

RATE = 48_000
CHANNELS = 2
MAX_SECONDS = 30
MAX_AUDIO_BYTES = 25 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024
MAX_TRACKS = 8
# Bound uncompressed media held in a single browser session.
MAX_SOURCES = 24
MAX_VERSIONS = 16
DEFAULT_MOODS = ("Unsorted", "Calm", "Tense", "Melancholic", "Joyful", "Urgent")
FORMATS = {"WAV": "audio/wav", "MP3": "audio/mpeg", "MP4": "video/mp4"}


class EditError(ValueError):
    """An actionable problem with an edit or its media."""


@dataclass(frozen=True)
class AudioSource:
    id: str
    pcm: bytes
    parent_id: str | None = None
    prompt: str = ""
    picture_id: str | None = None

    @property
    def seconds(self):
        return len(self.pcm) / (2 * CHANNELS * RATE)


@dataclass(frozen=True)
class Track:
    id: str
    source_id: str
    name: str
    end: float
    start: float = 0.0
    fade_in: float = 0.0
    fade_out: float = 0.0
    volume: int = 100
    mute: bool = False
    solo: bool = False


@dataclass(frozen=True)
class SavedEdit:
    id: str
    name: str
    bin_id: str
    tracks: tuple[Track, ...]
    picture_id: str | None
    parent_id: str | None
    duration: float
    wav: bytes
    prompt: str


def _ffmpeg(arguments, action, *, data=None):
    executable = shutil.which("ffmpeg")
    if not executable:
        raise EditError("Install FFmpeg and put it on PATH to edit or export audio.")
    try:
        result = subprocess.run(
            [executable, "-nostdin", "-hide_banner", "-loglevel", "error", *arguments],
            input=data, capture_output=True, timeout=45, check=False,
        )
    except subprocess.TimeoutExpired:
        raise EditError(f"{action} took too long. Try a shorter clip.") from None
    except OSError:
        raise EditError("FFmpeg could not start. Check that it is installed.") from None
    if result.returncode or not result.stdout:
        raise EditError(f"{action} failed. Choose a playable file and try again.")
    return result.stdout


def decode_source(data, *, parent_id=None, prompt="", picture_id=None):
    limit = MAX_VIDEO_BYTES if picture_id else MAX_AUDIO_BYTES
    if not data or len(data) > limit:
        raise EditError(f"Choose a playable file up to {limit // (1024 * 1024)} MB.")
    # Use a seekable local input so MP4 and M4A work with metadata at the end.
    # The allowlist prevents media containers from resolving remote URLs.
    try:
        with TemporaryDirectory(prefix="scenesound-edit-") as folder:
            path = Path(folder) / "source"
            path.write_bytes(data)
            pcm = _ffmpeg(
                ["-protocol_whitelist", "file", "-i", str(path), "-map", "0:a:0",
                 "-t", str(MAX_SECONDS), "-ac", str(CHANNELS), "-ar", str(RATE),
                 "-f", "s16le", "pipe:1"],
                "Reading audio",
            )
    except OSError:
        raise EditError("The source could not be opened in temporary storage.") from None
    # The same bytes can belong to distinct versions with different lineage.
    identity = sha256(data).hexdigest()
    parent_id = str(parent_id) if parent_id is not None else None
    source_id = sha256(repr((identity, parent_id, picture_id)).encode()).hexdigest()
    return AudioSource(source_id, pcm, parent_id, prompt, picture_id)


def open_track(source, name):
    return Track(uuid4().hex, source.id, name, end=source.seconds)


def update_clip(track, *, start, end, fade_in=None, fade_out=None):
    length = end - start
    return replace(
        track, start=start, end=end,
        fade_in=min(track.fade_in if fade_in is None else fade_in, length),
        fade_out=min(track.fade_out if fade_out is None else fade_out, length),
    )


def audible_tracks(tracks):
    soloed = any(track.solo and not track.mute for track in tracks)
    return [track for track in tracks if not track.mute and (track.solo or not soloed)]


def duration_of(tracks):
    return max((track.end for track in tracks), default=0.0)


def _clip_samples(track, source):
    start = round(track.start * RATE)
    end = round(track.end * RATE)
    samples = np.frombuffer(source.pcm, dtype="<i2").reshape(-1, CHANNELS)
    if not 0 <= start < end <= len(samples):
        raise EditError(f"Choose a valid trim range for {track.name}.")
    audio = samples[start:end].astype(np.float32) * (track.volume / (100 * 32768))
    fade_in = min(len(audio), round(track.fade_in * RATE))
    fade_out = min(len(audio), round(track.fade_out * RATE))
    if fade_in:
        audio[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)[:, None]
    if fade_out:
        audio[-fade_out:] *= np.linspace(1, 0, fade_out, dtype=np.float32)[:, None]
    return audio


def render_wav(tracks, sources, *, clip=None):
    """Render the mix in scene time, or one trimmed clip starting from zero."""
    if clip is not None:
        audio = _clip_samples(clip, sources[clip.source_id])
    else:
        if not tracks:
            raise EditError("Add a track before rendering your mix.")
        audio = np.zeros((round(duration_of(tracks) * RATE), CHANNELS), dtype=np.float32)
        for track in audible_tracks(tracks):
            samples = _clip_samples(track, sources[track.source_id])
            start = round(track.start * RATE)
            audio[start:start + len(samples)] += samples
    # Apply one gain to the entire output so the mix stays balanced at peaks.
    audio *= min(1.0, 1.0 / max(1.0, float(np.max(np.abs(audio)))))
    output = BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((CHANNELS, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(np.round(audio * 32767).astype("<i2").tobytes())
    return output.getvalue()


def encode_export(wav, format_name, *, video=None, video_duration=None):
    if format_name == "WAV":
        return wav
    if format_name == "MP3":
        return _ffmpeg(
            ["-f", "wav", "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "192k",
             "-f", "mp3", "pipe:1"], "Exporting MP3", data=wav,
        )
    if format_name == "MP4" and video and video_duration:
        # The mix already contains the edited original-audio track if audible.
        return create_preview(video, wav, min(MAX_SECONDS, video_duration), keep_source_audio=False)
    raise EditError("Add a video before exporting MP4.")


def save_edit(tracks, sources, *, name, bin_id, picture_id=None, parent_id=None):
    """Capture the mix and immutable settings while retaining all source tracks."""
    if not name.strip():
        raise EditError("Enter a version name.")
    linked = [sources[track.source_id] for track in tracks]
    parent_id = parent_id or next((source.parent_id for source in linked if source.parent_id), None)
    prompt = next((source.prompt for source in linked if source.prompt), "")
    return SavedEdit(
        uuid4().hex, name.strip(), bin_id, tuple(tracks), picture_id, parent_id,
        duration_of(tracks), render_wav(tracks, sources), prompt,
    )


def version_result(version, project_id, bins):
    """Handoff for the owner-checked save and comparison components."""
    filename = "".join(char if char.isalnum() or char in "-_" else "_" for char in version.name)
    return {
        "id": version.id, "project_id": project_id, "data": version.wav,
        "filename": f"{filename.strip('_') or 'scenesound_edit'}.wav", "mime": "audio/wav",
        "source": "edited", "status": "completed", "name": version.name,
        "mood": bins[version.bin_id], "duration": version.duration, "prompt": version.prompt,
        "parent_version_id": version.parent_id,
        "edit_settings": {
            "schema_version": 1, "mood_bin_id": version.bin_id, "picture_id": version.picture_id,
            "tracks": [asdict(track) for track in version.tracks],
        },
    }
