"""Bounded local conversion to complete PCM WAV for dependable browser playback."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

RATE = 44100
MAX_SECONDS = 30
MAX_INPUT_BYTES = 25 * 1024 * 1024
MAX_PCM_BYTES = RATE * 4 * MAX_SECONDS


class AudioError(ValueError):
    """An audio preparation error safe to display in the studio."""


def _format(data):
    if data[:4] == b'RIFF' and data[8:12] == b'WAVE': return 'wav'
    if data[:3] == b'ID3' or (len(data) > 1 and data[0] == 255 and data[1] & 224 == 224): return 'mp3'
    if data[4:8] == b'ftyp': return 'mov'
    if data[:4] == b'fLaC': return 'flac'
    if data[:4] == b'OggS': return 'ogg'
    raise AudioError('This is not a supported audio file. Use a playable MP3, WAV, M4A, OGG or FLAC file.')


def normalise_audio(data):
    """Return a seekable, complete 44.1-kHz stereo PCM WAV of at most 30 seconds."""
    if not isinstance(data, (bytes, bytearray)) or not data or len(data) > MAX_INPUT_BYTES:
        raise AudioError('Choose a nonempty audio file no larger than 25 MB.')
    data = bytes(data)
    format_name = _format(data)
    try:
        with TemporaryDirectory(prefix='scenesound-audio-') as folder:
            source = Path(folder) / 'source'
            source.write_bytes(data)
            result = subprocess.run(
                ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-protocol_whitelist', 'file',
                 '-f', format_name, '-i', str(source), '-map', '0:a:0', '-t', str(MAX_SECONDS),
                 '-ac', '2', '-ar', str(RATE), '-f', 's16le', 'pipe:1'],
                capture_output=True, timeout=45, check=False,
            )
    except (OSError, subprocess.TimeoutExpired):
        raise AudioError('Audio preparation could not finish. Check FFmpeg and try a shorter file.') from None
    if result.returncode or not result.stdout or len(result.stdout) > MAX_PCM_BYTES or len(result.stdout) % 4:
        raise AudioError('The audio file could not be read completely. Download the original result or upload another playable file.')
    output = BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        wav.writeframes(result.stdout)
    return output.getvalue()


def cached_audio(session, data):
    """Cache only in the current account/project session, never globally."""
    identity = sha256(data).hexdigest()
    cache = session.setdefault('studio_playback_cache', {})
    if identity not in cache:
        prepared = normalise_audio(data)
        if len(cache) >= 6:
            cache.pop(next(iter(cache)))
        cache[identity] = prepared
    return cache[identity]
