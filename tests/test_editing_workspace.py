"""Regression tests at the edit workspace's save, compare, and export boundary."""

import base64
from io import BytesIO
from unittest.mock import patch
import wave

import pytest

from editing_workspace import RATE, WorkspaceError, _handle_edit, _mix_audio


def stereo_wav(*, rate=RATE, channels=2):
    data = BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(rate * channels * 2))
    return data.getvalue()


def test_preview_does_not_add_source_audio_again():
    wav = stereo_wav()
    event = {
        "action": "export", "format": "mp4", "picture": "video-1",
        "wav": base64.b64encode(wav).decode(),
    }

    with patch("editing_workspace.create_preview", return_value=b"edited-mp4") as preview:
        result = _handle_edit(event, {"id": "project-1"}, {"id": "video-1", "seconds": 2.0},
                              b"footage", cloud=False)
    preview.assert_called_once_with(b"footage", wav, 2.0, keep_source_audio=False)
    assert result["mime"] == "video/mp4"
    assert result["data"] == b"edited-mp4"


def test_comparison_receives_the_saved_mix_with_metadata():
    wav = stereo_wav()
    event = {
        "action": "compare", "wav": base64.b64encode(wav).decode(),
        "version": "mix-1", "name": "Quiet ending", "mood": "Reflective", "parent": "generated-1",
    }
    project = {"id": "project-1"}

    with patch("editing_workspace.remember_completed") as remember:
        _handle_edit(event, project, None, None, cloud=False)

    passed_project, result = remember.call_args.args
    assert passed_project is project
    assert result["data"] == wav
    assert result["duration"] == 1
    assert result["name"] == "Quiet ending"
    assert result["mood"] == "Reflective"
    assert result["parent_version_id"] == "generated-1"


def test_rejects_invalid_or_truncated_workspace_audio():
    for data in (b"not-a-wav", stereo_wav(rate=16000), stereo_wav()[:-1]):
        with pytest.raises(WorkspaceError):
            _mix_audio(base64.b64encode(data).decode())
