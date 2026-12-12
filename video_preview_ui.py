"""Prototype 3's local FFmpeg preview controls for the shared SceneSound app."""
from hashlib import sha256
import gc
import math
import os
import threading

import requests
import streamlit as st

from media_autosave import autosave_media
from download_ui import download_file
from scene_preview import PreviewError, probe_video_metadata
from firebase_backend import BackendError
from google.api_core.exceptions import GoogleAPICallError
from mvp.preview_cache import build_project_preview, preview_key, worker_url


def _max_video_mb():
    raw = os.environ.get("SCENESOUND_MAX_VIDEO_MB", "100")
    try:
        return max(5, min(100, int(raw)))
    except ValueError:
        return 100


def inspect_uploaded_video(video_bytes):
    """Keep only the current upload's probe result in this user's session."""
    if not video_bytes:
        return None
    identity = sha256(video_bytes).hexdigest()
    probe = st.session_state.get("uploaded_video_probe", {})
    if probe.get("id") != identity:
        probe = {"id": identity, "duration": None, "has_audio": False, "error": None}
        try:
            max_mb = _max_video_mb()
            if len(video_bytes) > max_mb * 1024 * 1024:
                raise PreviewError(f"Use a video no larger than {max_mb} MB for this demo.")
            with st.spinner("Reading your uploaded clip…"):
                probe.update(probe_video_metadata(video_bytes))
            if probe["duration"] < 1:
                raise PreviewError("Choose a clip at least one second long.")
        except PreviewError as error:
            probe["error"] = str(error)
        st.session_state["uploaded_video_probe"] = probe
    if probe["error"]:
        st.warning(probe["error"])
        if st.button("Recheck video", key="retry_uploaded_video_probe"):
            st.session_state.pop("uploaded_video_probe", None)
            st.rerun()
    else:
        st.caption(f"Uploaded clip: {probe['duration']:.1f} seconds.")
    return probe


def _warm_worker_once():
    url = worker_url()
    if not url or st.session_state.get("_worker_warmed"):
        return
    st.session_state["_worker_warmed"] = True
    threading.Thread(
        target=lambda: _safe_ping(f"{url}/health"),
        daemon=True,
    ).start()


def _safe_ping(url):
    try:
        requests.get(url, timeout=5)
    except Exception:
        pass


def show_video_preview(video_bytes, audio_bytes, project, source, *, video_info=None, request=None, video_media_id=None):
    """Render a playable/exportable clip only on an explicit local build action."""
    if not video_bytes:
        st.caption("Upload a video or choose Use example video to combine it with this soundtrack.")
        return
    if not video_info or video_info.get("error"):
        st.caption("Resolve the video warning above before building a preview.")
        return
    _warm_worker_once()
    label = "soundtrack"
    prefix = f"preview_{project['id']}_{source}_{video_info['id'][:12]}"
    maximum = min(30, max(1, math.floor(video_info["duration"])))
    requested = (request or {}).get("duration")
    default = min(maximum, max(1, int(requested or 10)))
    with st.expander("Video preview settings · volume, fade & original sound"):
        if maximum == 1:
            length = 1
            st.caption("Preview length: 1 second.")
        else:
            length = st.slider(
                "Video preview length (seconds)", 1, maximum, default, key=f"{prefix}_length",
            )
        volume = st.slider("Soundtrack volume (%)", 0, 100, 100, key=f"{prefix}_volume") / 100
        max_fade = min(5.0, float(length))
        fade_key = f"{prefix}_fade"
        if fade_key in st.session_state:
            st.session_state[fade_key] = min(max_fade, max(0.0, float(st.session_state[fade_key])))
        fade = st.slider(
            "Ending fade (seconds)", 0.0, max_fade, 0.0,
            step=0.1, key=fade_key,
        )
        keep_original = st.checkbox(
            "Keep the clip's original audio", value=False,
            disabled=not video_info["has_audio"], key=f"{prefix}_keep_original",
        )
        if not video_info["has_audio"]:
            st.caption("This clip has no original audio track.")
        original_volume = 1.0
        if keep_original:
            original_volume = st.slider(
                "Original audio volume (%)", 0, 100, 40, key=f"{prefix}_original_volume",
            ) / 100
        st.caption("The new soundtrack replaces the original audio unless you choose to keep it.")

    st.caption(
        f"Combine the first {length} seconds of footage with your soundtrack. "
        "If the soundtrack ends earlier, the remaining soundtrack is silent. "
        "Previewing uses existing audio and does not generate a new track."
    )
    identity = preview_key(
        video_info["id"], sha256(audio_bytes).hexdigest(), length, volume, fade, keep_original, original_volume,
    )
    state_key = f"{source}_preview"
    previous = st.session_state.get(state_key)
    # Discard old MVP tuples, or results built from different media/mix settings.
    if not isinstance(previous, dict) or previous.get("identity") != identity:
        if st.session_state.pop(state_key, None) is not None:
            gc.collect()
    if st.button("Combine audio + video", key=f"build_{source}_preview"):
        try:
            with st.spinner(f"Preparing your scene with {label}…"):
                combined, cached = build_project_preview(
                    st.session_state["firebase_session"], project["id"], video_bytes, audio_bytes, length,
                    volume=volume, fade=fade, keep_original=keep_original, original_volume=original_volume,
                    source=source, prompt=(request or {}).get("prompt", ""), video_media_id=video_media_id,
                )
            st.session_state[state_key] = {"identity": identity, "data": combined, "cached": cached}
            st.session_state.pop("saved_media_index", None)
        except (PreviewError, BackendError) as error:
            st.error(str(error))
        except GoogleAPICallError:
            st.error("The project preview cache is unavailable. Try again shortly.")
    if state_key in st.session_state:
        preview_bytes = st.session_state[state_key]["data"]
        st.video(preview_bytes, format="video/mp4")
        filename = f"scenesound_{source}_preview.mp4"
        download_file(
            st, 'Download final video', preview_bytes,
            file_name=filename, mime='video/mp4', key=f'download_{source}_preview', identity=project['id'],
        )
        if not st.session_state[state_key].get("cached"):
            autosave_media(project, {'data': preview_bytes, 'filename': filename,
                'mime': 'video/mp4', 'prompt': (request or {}).get('prompt', ''),
                'source': 'sample_preview' if source == 'test' else 'generated_preview'},
                key=f"retry_{source}_preview_save", kind='video')
