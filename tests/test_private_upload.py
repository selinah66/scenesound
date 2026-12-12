"""Offline checks with a mocked private bucket and real media codecs."""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
import shutil
import subprocess
from unittest.mock import Mock

import pytest

import media_upload as upload
from comparison_player.player import player_html
from scene_preview import create_preview, probe_video_metadata

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
codecs = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')),
                            reason='requires FFmpeg and FFprobe')


@pytest.fixture
def bucket(monkeypatch):
    store = Mock()
    monkeypatch.setattr(upload, '_context', lambda session, project: (session, None, None))
    monkeypatch.setattr(upload, '_bucket', lambda app: store)
    monkeypatch.setattr(upload, 'check_upload_rate_limit', Mock())
    return store


@pytest.mark.parametrize('name,size', [('bad.exe', 4), ('empty.wav', 0), ('path/name.mp3', 10),
                                       ('big.wav', 25 * 1024**2 + 1), ('bad.mp4', 100)])
def test_bad_requests_are_never_signed(bucket, name, size):
    with pytest.raises(upload.CloudStorageError):
        upload.issue('a', 'p', 'audio', name, size)
    bucket.blob.assert_not_called()


def test_ticket_scope_expiry_and_size(bucket):
    ticket, _ = upload.issue('a', 'p', 'audio', 'track.mp3', 123)
    assert ticket.path.startswith('staging/') and 'track' not in ticket.path
    blob = bucket.blob.return_value
    args = blob.generate_signed_url.call_args.kwargs
    assert args['method'] == 'PUT' and args['content_type'] == 'audio/mpeg'
    assert args['headers'] == {'Content-Length': '123', 'x-goog-if-generation-match': '0'}
    assert args['expiration'] == ticket.expires
    expired = replace(ticket, expires=ticket.expires - timedelta(minutes=6))
    for owner, project, grant, nonce in [('b','p',ticket,ticket.nonce), ('a','q',ticket,ticket.nonce),
                                         ('a','p',ticket,'users/b'), ('a','p',expired,ticket.nonce)]:
        with pytest.raises(upload.CloudStorageError):
            upload.receive(owner, project, grant, nonce)
    blob.reload.assert_not_called()
    blob.generation = 7
    blob.size = 999
    with pytest.raises(upload.CloudStorageError):
        upload.receive('a', 'p', ticket, ticket.nonce)
    blob.download_as_bytes.assert_not_called()
    blob.delete.assert_called_once_with(if_generation_match=7, timeout=10)


@codecs
def test_complete_and_decodable_exports(bucket, tmp_path):
    video = (EXAMPLES / 'demo_video.mp4').read_bytes()
    upload.validate(video, 'clip.mp4', 'video')
    tracks = {}
    for letter in 'ABCD':
        path = tmp_path / (letter + '.wav')
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                        f'sine=frequency={ord(letter)*8}:duration=1', str(path)], check=True)
        audio = path.read_bytes()
        ticket, _ = upload.issue('a','p','audio',path.name,len(audio))
        blob = bucket.blob.return_value
        blob.generation, blob.size, blob.content_type, blob.content_encoding = 5,len(audio),'audio/wav',None
        blob.download_as_bytes.return_value = audio
        assert upload.receive('a','p',ticket,ticket.nonce) == audio
        tracks[letter] = create_preview(video, audio, 2, fade_out=.25, soundtrack_volume=.6)
        meta = probe_video_metadata(tracks[letter])
        assert meta['has_audio'] and abs(meta['duration'] - 2) < .2
        upload.validate(tracks[letter], 'download.mp4', 'video')
        if len(tracks) >= 2:
            html = player_html(tracks, {k:k for k in tracks})
            assert html.count('data:video/mp4;base64,') == len(tracks)
    assert len(set(tracks.values())) == 4


@codecs
def test_bad_content_and_duration(tmp_path):
    for data, name in [(b'bad', 'broken.mp3'), (b'RIFFwrongWAVE', 'bad.wav'),
                       ((EXAMPLES / 'demo_video.mp4').read_bytes(), 'wrong.m4a')]:
        with pytest.raises(upload.CloudStorageError):
            upload.validate(data, name, 'audio')
    long = tmp_path / 'long.wav'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=31',str(long)], check=True)
    with pytest.raises(upload.CloudStorageError, match='30 seconds'):
        upload.validate(long.read_bytes(), long.name, 'audio')
