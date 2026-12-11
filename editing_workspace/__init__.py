"""Mount the post-generation soundtrack workspace and connect its edited mix."""

import base64
from binascii import Error as Base64Error
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import wave

import streamlit as st
from streamlit.components.v1 import declare_component

from cloud_storage import CloudStorageError, save_audio
from firebase_backend import BackendError
from comparison_ui import remember_completed
from scene_preview import PreviewError, create_preview
from audio_metadata import version_metadata
from media_audio import normalise_audio, AudioError, MAX_INPUT_BYTES

MAX_SECONDS = 30
RATE = 44100
MAX_WAV_BYTES = RATE * 4 * MAX_SECONDS + 44
STATE_KEY = "soundtrack_workspaces"
_AUDIO_EXTENSIONS = {
    ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
    ".ogg": "audio/ogg", ".flac": "audio/flac",
}
_component = declare_component("sound_workspace", path=str(Path(__file__).parent / "frontend"))


class WorkspaceError(ValueError):
    """An error that can be displayed inside the workspace."""


def _convert(arguments, *, data=None):
    try:
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *arguments],
            input=data, capture_output=True, timeout=45, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise WorkspaceError("FFmpeg could not finish. Check that it is installed and try a shorter clip.") from None
    if result.returncode or not result.stdout:
        raise WorkspaceError("The audio could not be encoded. Try a playable file.") from None
    return result.stdout


def _original_audio(video):
    with TemporaryDirectory(prefix="scenesound-original-") as folder:
        source = Path(folder) / "footage.mp4"
        source.write_bytes(video)
        pcm = _convert(
            ["-protocol_whitelist", "file", "-f", "mov", "-i", str(source), "-map", "0:a:0",
             "-t", str(MAX_SECONDS), "-ac", "2", "-ar", str(RATE), "-f", "s16le", "pipe:1"],
        )
    output = BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    return output.getvalue()


def _mix_audio(value):
    """Accept only the bounded stereo PCM format produced by the browser mixer."""
    if not isinstance(value, str) or len(value) > 4 * ((MAX_WAV_BYTES + 2) // 3):
        raise WorkspaceError("The edited mix exceeds the 30-second workspace limit.")
    try:
        data = base64.b64decode(value, validate=True)
        if len(data) > MAX_WAV_BYTES:
            raise ValueError
        with wave.open(BytesIO(data), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (2, 2, RATE):
                raise ValueError
            frames = wav.getnframes()
            if not 0 < frames <= MAX_SECONDS * RATE or len(wav.readframes(frames)) != 4 * frames:
                raise ValueError
    except (Base64Error, ValueError, EOFError, wave.Error):
        raise WorkspaceError("The edited mix is incomplete. Render the mix again.") from None
    return data, frames / RATE


def _media_url(data, mime, project_id, slot, *, filename=None):
    return st.runtime.get_instance().media_file_mgr.add(
        data, mime, f"soundtrack_workspace.{project_id}.{slot}",
        file_name=filename, is_for_static_download=filename is not None,
    )


def _record(project, record, index, *, seed, state=None):
    signature = record.get("signature") or ()
    requested_type = record.get("audio_type") or (signature[2] if len(signature) > 2 else "")
    # Saved media uses kind='audio'; only editor categories belong on tracks.
    kind = record.get("kind") if record.get("kind") in ("Ambience", "Music", "Action & Foley") else {
        "Ambience": "Ambience", "Instrumental music": "Music", "Sound effect": "Action & Foley",
    }.get(requested_type, "Music")
    filename = record.get("filename", "soundtrack.wav")
    version = record.get("generation_id") or record.get("edit_id") or record.get("id") or record.get("version")
    digest = sha256(record["data"])
    digest.update(str(version or "").encode())
    source_id = digest.hexdigest()
    cache = (state if state is not None else {}).setdefault("audio_uris", {})
    audio_digest = sha256(record["data"]).hexdigest()
    if audio_digest not in cache:
        wav = normalise_audio(record["data"])
        if len(cache) >= 15:
            cache.pop(next(iter(cache)))
        cache[audio_digest] = "data:audio/wav;base64," + base64.b64encode(wav).decode("ascii")
    return {
        "id": source_id,
        "url": cache[audio_digest],
        "name": record.get("name") or record.get("version_name") or (f"Soundtrack v{record['version']}" if record.get("version") else Path(filename).stem),
        "kind": kind,
        "mood": record.get("mood") or (signature[1] if len(signature) > 1 else None),
        "version": str(version) if version else source_id,
        "prompt": record.get("prompt") or "",
        "seed": record.get("seed", seed),
    }


def _picture(project, state, video, info, display_name):
    if not video or not info or info.get("error"):
        return None
    identity = info["id"]
    if state.get("picture_id") != identity:
        state.update(picture_id=identity, original=None)
        if info.get("has_audio"):
            try:
                state["original"] = _original_audio(video)
            except (OSError, WorkspaceError):
                st.warning("The video is available in the workspace. Its original audio could not be extracted.")
    picture = {
        "id": identity,
        "url": _media_url(video, "video/mp4", project["id"], "video"),
        "name": display_name or "Original footage",
        "seconds": min(MAX_SECONDS, info["duration"]),
    }
    if state.get("original"):
        picture["original"] = {
            "id": f"{identity}-source-audio",
            "url": "data:audio/wav;base64," + base64.b64encode(state["original"]).decode("ascii"),
        }
    return picture


def _handle_edit(event, project, picture, video, *, cloud):
    action = event.get("action")
    if action == 'library':
        from project_state import validate_library, save_document, sync_library_media, apply_library_labels
        pid = project['id']
        clean = validate_library(event.get('library'))
        if cloud:
            version = save_document(st.session_state['firebase_session'], pid, clean,
                                    st.session_state.get(f'{pid}_editor_library_version'), 'library')
            st.session_state[f'{pid}_editor_library_version'] = version
        st.session_state[f'{pid}_editor_library'] = clean
        apply_library_labels(st.session_state, pid, clean)
        if cloud:
            sync_library_media(st.session_state['firebase_session'], pid, clean)
            st.session_state.pop('saved_media_index', None)
        return {'message': 'Mood bins and version labels saved to this project.' if cloud else 'Mood organization updated for this demo session.'}
    if action == "decode":
        encoded = event.get("audio")
        if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_INPUT_BYTES + 2) // 3):
            raise WorkspaceError("Choose an audio file no larger than 25 MB.")
        try:
            decoded = base64.b64decode(encoded, validate=True)
            wav = normalise_audio(decoded)
        except (Base64Error, AudioError):
            raise WorkspaceError("This file could not be decoded. Use a playable MP3, WAV, M4A, OGG or FLAC file.") from None
        return {"audio": "data:audio/wav;base64," + base64.b64encode(wav).decode("ascii")}
    if action not in ("export", "save", "compare", "stash"):
        raise WorkspaceError("Unknown workspace action.")
    wav, duration = _mix_audio(event.get("wav"))
    if action == "export":
        format_name = event.get("format")
        scope = "clip" if event.get("single") is True else "mix"
        if format_name == "mp3":
            data = _convert(["-f", "wav", "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "192k",
                             "-f", "mp3", "pipe:1"], data=wav)
            mime = "audio/mpeg"
        elif format_name == "mp4" and picture and picture["id"] == event.get("picture") and scope == "mix":
            # The browser mix already contains the edited original track if audible.
            data = create_preview(video, wav, picture["seconds"], keep_source_audio=False)
            mime = "video/mp4"
        else:
            raise WorkspaceError("Open the matching footage to export MP4, or choose an audio format.")
        return {"data": data, "mime": mime, "filename": f"scenesound_{scope}.{format_name}"}

    name = str(event.get("name") or "").strip()[:80]
    if not name:
        raise WorkspaceError("Enter a version name.")
    filename = re.sub(r"[^\w-]+", "_", name).strip("_") or "scenesound_edit"
    result = {
        "data": wav, "duration": duration, "mime": "audio/wav", "filename": filename + ".wav",
        # Browser mix IDs are not Firestore media IDs. Only a confirmed private
        # save may populate `id`, which comparison uses to update saved records.
        "name": name, "edit_id": str(event.get("version") or "")[:120],
        "parent_version_id": str(event.get("parent") or "")[:120] or None,
        "mood": str(event.get("mood") or "Unsorted")[:48], "source": "edited",
        "prompt": str(event.get("prompt") or "")[:10000],
    }
    if action in ("compare", "stash"):
        if cloud:
            try:
                from media_autosave import ensure_saved
                ensure_saved(st.session_state, project['id'], result)
            except Exception:
                # Keep the render even if private storage is temporarily down.
                if action == 'compare':
                    remember_completed(project, result)
                _remember_edit(project, result)
                return {'message': f'"{name}" is ready locally, but automatic saving could not be confirmed. Retry saving below or download a copy.'}
        if action == "compare":
            remember_completed(project, result)
        _remember_edit(project, result)
        suffix = ' Saved automatically to this project.' if cloud else ' Available for this demo visit.'
        return {"message": (f'Added "{name}" to comparison.' if action == "compare" else
                            f'"{name}" is ready to preview or download.') + suffix, 'saved': cloud}
    if not cloud:
        raise WorkspaceError("Project storage is available when you sign in.")
    result["id"] = save_audio(
        st.session_state["firebase_session"], project["id"], wav, filename=result["filename"],
        mime=result["mime"], prompt=result["prompt"], duration=duration, source="edited",
        metadata=version_metadata(result),
    )
    remember_completed(project, result)
    _remember_edit(project, result)
    st.session_state.pop("saved_media_index", None)
    return {"message": f'Saved "{name}" as a WAV in Saved project files.', 'saved': True}


def _remember_edit(project, result):
    """Keep completed mixes available to the editor and comparison after navigation."""
    result = {**result, "project_id": project["id"]}
    previous = st.session_state.get("edited_audio_versions", [])
    identity = result.get("edit_id") or sha256(result["data"]).hexdigest()
    previous = [r for r in previous if r.get("project_id") == project["id"]
                and (r.get("edit_id") or sha256(r["data"]).hexdigest()) != identity]
    st.session_state["edited_audio_versions"] = [*previous, result][-12:]
    st.session_state["studio_selected_audio"] = result


def show_sound_workspace(project, *, completed=(), video=None, video_info=None, video_name=None,
                         opened=None, demo=False, active=True):
    """Use the authenticated project context and only completed audio inputs."""
    records = [item for item in completed if item and item.get("data")
               and item.get("status", "completed") == "completed"]
    if opened and opened.get("project_id") == project["id"] and opened.get("kind") == "audio":
        records.append(opened)

    project_id = project["id"]
    state = st.session_state.setdefault(STATE_KEY, {}).setdefault(project_id, {})
    if not active and not state.get("opened"):
        return
    if not records and not state.get("opened"):
        st.caption("Generate audio or open saved project audio to start editing.")
        return
    state["opened"] = True
    cloud = not demo and bool(st.session_state.get("firebase_session"))
    with st.container(key="workspace_preparation_status"):
        if active:
            audio = []
            for item in records[:15]:
                try:
                    audio.append(_record(project, item, len(audio), seed=not audio, state=state))
                except AudioError as error:
                    st.warning(f"{item.get('filename', 'Audio')}: {error}")
            state["prepared_audio"] = audio
        audio = state.get("prepared_audio", [])
        picture = _picture(project, state, video, video_info, video_name)
    response = dict(state.get("response", {}))
    if "data" in response:
        response["url"] = _media_url(response.pop("data"), response.pop("mime"), project_id,
                                     "export", filename=response["filename"])
    event = _component(
        workspace={
            "title": project.get("title", "SceneSound project"), "maxSeconds": MAX_SECONDS,
            "audio": audio, "picture": picture, "cloud": cloud, "demo": demo,
            "active": active,
            "library": st.session_state.get(f'{project_id}_editor_library', {}),
        },
        response=response, key=f"sound_workspace_{project_id}", default=None,
    )
    if not isinstance(event, dict) or not isinstance(event.get("id"), str):
        return
    request_id = event["id"]
    if request_id == response.get("id"):
        return
    try:
        result = _handle_edit(event, project, picture, video, cloud=cloud)
    except (WorkspaceError, PreviewError, CloudStorageError, BackendError) as error:
        result = {"error": str(error)}
    state["response"] = {"id": request_id, **result}
    st.rerun()
