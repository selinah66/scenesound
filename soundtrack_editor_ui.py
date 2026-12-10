"""The soundtrack editor panel for an already-authorized SceneSound project."""

from dataclasses import replace
from hashlib import sha256
from html import escape
from pathlib import Path
from uuid import uuid4

import numpy as np
import streamlit as st

from media_ui import save_audio_button
from mvp.soundtrack_editing import (
    DEFAULT_MOODS, FORMATS, MAX_SECONDS, MAX_SOURCES, MAX_TRACKS, MAX_VERSIONS, RATE,
    EditError, audible_tracks, decode_source, duration_of, encode_export, open_track, render_wav,
    save_edit, update_clip, version_result,
)
from scene_preview import PreviewError

ROOT = Path(__file__).resolve().parent
STATE_KEY = "soundtrack_editor"
AUDIO_TYPES = ["mp3", "wav", "flac", "ogg", "m4a"]


def _workspace(project_id):
    state = st.session_state.get(STATE_KEY)
    if state is None or state["project_id"] != project_id:
        state = {
            "project_id": project_id, "sources": {}, "tracks": [], "versions": {},
            "bins": {name.lower(): name for name in DEFAULT_MOODS}, "comparison": set(),
            "parent": None, "picture": None, "demo": False, "epoch": 0, "mood": "unsorted", "trims": {},
        }
        st.session_state[STATE_KEY] = state
    return state


def comparison_edits(session, project_id):
    """Supply explicit, project-scoped selections to the comparison panel."""
    state = session.get(STATE_KEY)
    if not state or state["project_id"] != project_id:
        return []
    return [
        version_result(version, project_id, state["bins"])
        for version in state["versions"].values()
        if version.id in state["comparison"]
    ]


def _notice(state, message):
    state["notice"] = message
    st.rerun()


def _bin_name(bins, name, *, current=None):
    name = name.strip()
    if not name or any(label.casefold() == name.casefold() for key, label in bins.items() if key != current):
        raise EditError("Enter a distinct mood bin name.")
    return name


def _library(state, project, prefix, local_demo):
    bins, versions = state["bins"], state["versions"]
    st.subheader("Mood bins")
    selected_bin = st.selectbox(
        "Browse by mood", [None, *bins], key=f"{prefix}_bin",
        format_func=lambda item: "All moods" if item is None else bins[item],
    )
    with st.expander("Create or rename a bin"):
        target = selected_bin or "unsorted"
        mode = st.radio("Bin action", ["Create", "Rename"], horizontal=True, key=f"{prefix}_bin_action")
        suffix = f"{mode}_{target}"
        with st.form(f"{prefix}_bin_form_{suffix}"):
            label = st.text_input(
                "Bin name", value=bins[target] if mode == "Rename" else "", max_chars=48,
            )
            if mode == "Rename":
                st.caption(f"Renaming {bins[target]}. Choose a bin above to rename another.")
            if st.form_submit_button("Save bin"):
                try:
                    key = target if mode == "Rename" else uuid4().hex
                    if mode == "Create" and len(bins) >= 24:
                        raise EditError("This workspace already has 24 mood bins. Rename an existing bin.")
                    bins[key] = _bin_name(bins, label, current=key)
                    _notice(state, f"Mood bin saved as {bins[key]}.")
                except EditError as error:
                    st.error(str(error))

    st.subheader("Saved versions")
    visible = [key for key, version in reversed(list(versions.items()))
               if selected_bin is None or version.bin_id == selected_bin]
    if not visible:
        st.caption("No versions here yet. Save an edit or choose another mood bin.")
        return

    picked = st.selectbox(
        "Choose a version", visible, key=f"{prefix}_version_{selected_bin}",
        format_func=lambda key: f"{versions[key].name} · {bins[versions[key].bin_id]}",
    )
    version = versions[picked]
    result = version_result(version, project["id"], bins)
    st.caption(f"{version.duration:.2f} s · {len(version.tracks)} track(s)")
    st.audio(version.wav, format="audio/wav")
    if st.button("Open in editor", key=f"{prefix}_open_{picked}"):
        state.update(
            tracks=list(version.tracks), parent=version.id, picture=version.picture_id,
            epoch=state["epoch"] + 1, mood=version.bin_id, trims={},
            demo=version.picture_id == "bundled-demo",
        )
        _notice(state, f"Opened {version.name}. Save a new version to keep further edits.")
    with st.expander("Rename or move version"):
        with st.form(f"{prefix}_rename_{picked}_{version.name}_{version.bin_id}"):
            name = st.text_input("Version name", value=version.name, max_chars=80)
            bin_id = st.selectbox("Move to mood bin", list(bins), index=list(bins).index(version.bin_id),
                                  format_func=bins.__getitem__)
            if st.form_submit_button("Update version"):
                if name.strip():
                    versions[picked] = replace(version, name=name.strip(), bin_id=bin_id)
                    _notice(state, "Version updated.")
                st.error("Enter a version name.")
    st.download_button(
        "Download version WAV", version.wav, result["filename"], result["mime"],
        on_click="ignore", key=f"{prefix}_download_{picked}",
    )
    if picked in state["comparison"]:
        st.caption("Marked for comparison")
    elif st.button("Mark for comparison", key=f"{prefix}_compare_{picked}"):
        state["comparison"].add(picked)
        _notice(state, f"{version.name} is ready for the comparison panel.")
    if not local_demo:
        save_audio_button(project, result, key=f"{prefix}_cloud_{picked}", label="Save WAV to project")


def _add_audio(state, data, name, *, parent_id=None, prompt="", picture=None, picture_info=None):
    first_track = not state["tracks"]
    include_source = first_track and picture and picture_info and picture_info.get("has_audio")
    count = 2 if include_source else 1
    if len(state["tracks"]) + count > MAX_TRACKS:
        raise EditError(f"Use up to {MAX_TRACKS} tracks. Remove a track to add another.")
    added = [(name, decode_source(data, parent_id=parent_id, prompt=prompt))]
    if include_source:
        added.append(("Original audio", decode_source(picture, picture_id=picture_info["id"])))
    _add_sources(state, added)
    if first_track:
        state["picture"] = picture_info["id"] if picture_info else None


def _add_sources(state, added):
    sources = {source.id: source for _, source in added}
    if len(state["sources"].keys() | sources.keys()) > MAX_SOURCES:
        raise EditError("This session has reached its source limit. Download your edits before starting a fresh session.")
    if len(state["tracks"]) + len(added) > MAX_TRACKS:
        raise EditError(f"Use up to {MAX_TRACKS} tracks. Remove a track to add another.")
    state["sources"].update(sources)
    state["tracks"].extend(open_track(source, name) for name, source in added)


def _picture(state, video_bytes, video_info):
    if video_bytes:
        return video_bytes, video_info
    if state["demo"]:
        data = (ROOT / "examples/preview-demo.mp4").read_bytes()
        return data, {"id": "bundled-demo", "duration": 10.0, "has_audio": True}
    return None, None


def _import_panel(state, prefix, completed, sample_audio, opened, picture, picture_info):
    if not state["tracks"]:
        st.caption("Start with the sample mix, completed audio, or audio from your files.")
        if st.button("Load sample mix", type="primary", key=f"{prefix}_demo"):
            data = (ROOT / "static/demo-audio.mp3").read_bytes()
            use_demo_picture = not picture or not picture_info
            if use_demo_picture:
                picture, picture_info = _picture({"demo": True}, None, None)
            with st.spinner("Preparing sample mix…"):
                _add_audio(state, data, "Soft score", picture=picture, picture_info=picture_info)
                state["demo"] = use_demo_picture
            _notice(state, "Sample mix loaded. Drag the trim handles or set exact times below.")
    clips = []
    seen = set()
    for record in completed:
        if not record or not record.get("data") or record.get("status", "completed") != "completed":
            continue
        identity = record.get("id") or record.get("generation_id") or record.get("version")
        if identity is not None and identity in seen:
            continue
        seen.add(identity)
        if record.get("version"):
            label = f"Soundtrack v{record['version']}"
        else:
            label = "Latest completed soundtrack"
        clips.append((record.get("name") or label, record))
    if sample_audio:
        clips.append(("MVP sample audio", {"data": sample_audio}))
    if opened and opened.get("data"):
        clips.append((Path(opened["filename"]).stem, opened))

    with st.expander("Add tracks", expanded=not state["tracks"]):
        if clips:
            choice = st.selectbox("Completed or opened audio", range(len(clips)),
                                  format_func=lambda i: clips[i][0], key=f"{prefix}_input")
            if st.button("Add soundtrack", key=f"{prefix}_add_result"):
                name, result = clips[choice]
                first_track = not state["tracks"]
                with st.spinner("Reading soundtrack…"):
                    _add_audio(
                        state, result["data"], name,
                        parent_id=result.get("id") or result.get("generation_id") or result.get("version"),
                        prompt=result.get("prompt", ""), picture=picture, picture_info=picture_info,
                    )
                signature = result.get("signature") or ()
                mood = result.get("mood") or (signature[1] if len(signature) > 1 else None)
                if first_track and isinstance(mood, str):
                    state["mood"] = next(
                        (key for key, label in state["bins"].items() if label.casefold() == mood.casefold()),
                        mood.casefold() if mood.casefold() in state["bins"] else "unsorted",
                    )
                _notice(state, f"Added {name}.")

        upload = st.file_uploader("Audio file", type=AUDIO_TYPES, max_upload_size=25, key=f"{prefix}_upload")
        if st.button("Add audio file", disabled=upload is None, key=f"{prefix}_add_file"):
            with st.spinner("Reading audio file…"):
                _add_audio(
                    state, upload.getvalue(), Path(upload.name).stem[:80],
                    picture=picture, picture_info=picture_info,
                )
            _notice(state, "Added audio file.")

        if picture_info and picture_info.get("has_audio"):
            picture_id = picture_info["id"]
            already_added = any(state["sources"][t.source_id].picture_id == picture_id for t in state["tracks"])
            if st.button("Add original audio", key=f"{prefix}_original", disabled=already_added):
                with st.spinner("Reading original audio…"):
                    if state["picture"] and state["picture"] != picture_id:
                        raise EditError("Open the matching video before adding original audio to this mix.")
                    original = decode_source(picture, picture_id=picture_id)
                    _add_sources(state, [("Original audio", original)])
                state["picture"] = picture_id
                _notice(state, "Added original audio. Its volume, mute, and solo controls are on the track.")


def _timeline(tracks):
    duration = duration_of(tracks)
    audible = {track.id for track in audible_tracks(tracks) if track.volume}
    lanes = []
    for track in tracks:
        name = escape(track.name, quote=True)
        label = f"{name}, {track.start:.2f} to {track.end:.2f} seconds"
        left = 100 * track.start / duration
        width = 100 * (track.end - track.start) / duration
        tone = "active" if track.id in audible else "inaudible"
        lanes.append(
            f'<div class="edit-lane" aria-label="{label}">'
            f'<span class="edit-lane-label" title="{name}">{name}</span>'
            f'<span class="edit-lane-time"><i class="{tone}" style="left:{left:.3f}%;width:{width:.3f}%"></i></span>'
            '</div>'
        )
    scale = f'<div class="edit-scale"><span>0.00 s</span><span>{duration:.2f} s</span></div>'
    st.html('<div class="edit-timeline" role="group" aria-label="Mix timeline">'
            + scale + "".join(lanes) + "</div>")


def _waveform(track, source):
    data = np.frombuffer(source.pcm, dtype="<i2")[::2]
    step = max(1, len(data) // 48)
    bars = []
    for at in range(0, len(data), step):
        peak = np.max(np.abs(data[at:at + step].astype(np.int32))) / 32768
        outside = not track.start <= (at + step / 2) / RATE <= track.end
        bars.append(f'<i class="{"outside" if outside else ""}" style="height:{10 + peak * 90:.1f}%"></i>')
    return '<div class="edit-wave" aria-hidden="true">' + "".join(bars) + "</div>"


def _track_controls(state, prefix, track, source, *, expanded):
    key = f"{prefix}_{state['epoch']}_{track.id}"

    def sync_trim(changed):
        if changed == "range":
            start, end = st.session_state[f"{key}_range"]
        else:
            start = st.session_state[f"{key}_start"]
            end = st.session_state[f"{key}_end"]
        if round(end * RATE) <= round(start * RATE):
            start, end = state["trims"].get(track.id, (track.start, track.end))
            state["notice"] = "Trim end must come after trim start."
        st.session_state[f"{key}_range"] = (start, end)
        st.session_state[f"{key}_start"] = start
        st.session_state[f"{key}_end"] = end
        for fade_key in (f"{key}_fade_in", f"{key}_fade_out"):
            if fade_key in st.session_state:
                st.session_state[fade_key] = min(st.session_state[fade_key], end - start)
        state["trims"][track.id] = (start, end)

    with st.expander(track.name, expanded=expanded):
        st.html(_waveform(track, source))
        mix_cols = st.columns([2, 1, 1])
        volume = mix_cols[0].slider("Volume (%)", 0, 100, track.volume, key=f"{key}_volume")
        mute = mix_cols[1].checkbox("Mute", track.mute, key=f"{key}_mute")
        solo = mix_cols[2].checkbox("Solo", track.solo, key=f"{key}_solo")
        start, end = st.slider(
            "Trim range (seconds)", 0.0, source.seconds, (track.start, track.end),
            step=0.01, key=f"{key}_range", on_change=sync_trim, args=("range",),
        )
        times = st.columns(2)
        times[0].number_input("Trim start (s)", 0.0, source.seconds, track.start, step=0.01,
                              key=f"{key}_start", on_change=sync_trim, args=("start",))
        times[1].number_input("Trim end (s)", 0.0, source.seconds, track.end, step=0.01,
                              key=f"{key}_end", on_change=sync_trim, args=("end",))
        fades = st.columns(2)
        fade_in = fades[0].number_input("Fade in (s)", 0.0, source.seconds, track.fade_in,
                                       step=0.1, key=f"{key}_fade_in")
        fade_out = fades[1].number_input("Fade out (s)", 0.0, source.seconds, track.fade_out,
                                        step=0.1, key=f"{key}_fade_out")
        if max(fade_in, fade_out) > end - start:
            st.caption("Fades are capped to the trimmed clip length.")
        name = st.text_input("Track name", value=track.name, max_chars=80, key=f"{key}_name")
        updated = update_clip(
            replace(track, name=name.strip() or track.name, volume=volume, mute=mute, solo=solo),
            start=start, end=end, fade_in=fade_in, fade_out=fade_out,
        )
        actions = st.container(horizontal=True)
        if actions.button("Preview clip", key=f"{key}_listen"):
            state["clip_preview"] = updated, render_wav([], state["sources"], clip=updated)
        preview = state.get("clip_preview")
        if preview and preview[0] == updated:
            st.audio(preview[1], format="audio/wav")
        if actions.button("Remove track", key=f"{key}_remove"):
            state["tracks"].remove(track)
            state["trims"].pop(track.id, None)
            referenced = {track.source_id for version in state["versions"].values() for track in version.tracks}
            referenced.update(item.source_id for item in state["tracks"])
            if track.source_id not in referenced:
                state["sources"].pop(track.source_id, None)
            if not state["tracks"]:
                state.update(parent=None, picture=None, demo=False)
            _notice(state, f"Removed {track.name} from this mix.")
        return updated


def _outputs(state, prefix, video, meta, monitor):
    tracks, sources = state["tracks"], state["sources"]
    identity = (tuple(tracks), meta["id"] if meta else None)
    st.subheader("Mix playback")
    audible = audible_tracks(tracks)
    st.caption("Audible: " + (", ".join(track.name for track in audible if track.volume) or "None"))
    if st.button("Build mix preview", type="primary", key=f"{prefix}_listen"):
        with st.spinner("Rendering mix preview…"):
            wav = render_wav(tracks, sources)
            preview_format = "MP4" if video and meta else "WAV"
            data = encode_export(wav, preview_format, video=video, video_duration=meta["duration"] if meta else None)
            state["mix_preview"] = identity, preview_format, data
    preview = state.get("mix_preview")
    if preview and preview[0] == identity:
        if preview[1] == "MP4":
            monitor.video(preview[2], format="video/mp4", alt="Video with the edited mix")
        else:
            monitor.audio(preview[2], format="audio/wav")
    else:
        if video:
            monitor.video(video, format="video/mp4", muted=True, alt="Scene footage")
        if preview:
            st.caption("Use Build mix preview to hear the latest changes.")

    with st.expander("Save as new version", expanded=True):
        with st.form(f"{prefix}_save_{state['epoch']}"):
            name = st.text_input("Version name", max_chars=80, placeholder="e.g. Soft ending")
            bin_id = st.selectbox("Mood bin", list(state["bins"]), index=list(state["bins"]).index(state["mood"]),
                                  format_func=state["bins"].__getitem__)
            if st.form_submit_button("Save new version"):
                try:
                    if len(state["versions"]) >= MAX_VERSIONS:
                        raise EditError(f"This session can hold up to {MAX_VERSIONS} versions. Download them before starting a fresh session.")
                    version = save_edit(
                        tracks, sources, name=name, bin_id=bin_id, parent_id=state["parent"],
                        picture_id=state["picture"] or (meta["id"] if meta else None),
                    )
                    state["versions"][version.id] = version
                    state["mood"] = bin_id
                    _notice(state, f"Saved {version.name} in {state['bins'][bin_id]}.")
                except EditError as error:
                    st.error(str(error))

    with st.expander("Export your edit"):
        format_name = st.radio("Format", list(FORMATS), horizontal=True, key=f"{prefix}_format")
        scope = "Full mix"
        clip = None
        if format_name != "MP4":
            scope = st.radio("Export", ["Full mix", "One clip"], horizontal=True, key=f"{prefix}_export_scope")
        if scope == "One clip":
            index = st.selectbox("Clip", range(len(tracks)), format_func=lambda i: tracks[i].name,
                                 key=f"{prefix}_export_track")
            clip = tracks[index]
        disabled = format_name == "MP4" and not (video and meta)
        if disabled:
            st.caption("Add matching footage to export MP4.")
        export_id = identity, format_name, clip
        if st.button("Prepare download", disabled=disabled, key=f"{prefix}_prepare"):
            with st.spinner(f"Preparing {format_name}…"):
                data = encode_export(
                    render_wav(tracks, sources, clip=clip), format_name, video=video,
                    video_duration=meta["duration"] if meta else None,
                )
                state["export"] = export_id, data
        export = state.get("export")
        if export and export[0] == export_id:
            st.download_button(
                f"Download {format_name}", export[1], f"scenesound_edit.{format_name.lower()}",
                FORMATS[format_name], on_click="ignore", key=f"{prefix}_download",
            )


def show_soundtrack_editor(project, *, video_bytes=None, video_info=None, completed=(),
                           sample_audio=None, opened=None, local_demo=False):
    """Mount under the app's project workflow. Editing uses completed media only."""
    state = _workspace(project["id"])
    if not opened or opened.get("project_id") != project["id"] or opened.get("kind") != "audio":
        opened = None
    prefix = f"soundtrack_edit_{project['id']}"
    st.html(ROOT / "ui/soundtrack_editor.css")
    with st.container(key="soundtrack_editor_panel"):
        st.html('<h2 id="edit-soundtrack">Edit soundtrack</h2>')
        st.caption("Trim, fade, and mix your tracks. Save alternate versions in mood bins to revisit them in this session.")
        if notice := state.pop("notice", None):
            st.info(notice)
        library, studio = st.columns([1, 2.25], gap="medium")
        with library.container(key="soundtrack_edit_library"):
            _library(state, project, prefix, local_demo)
        with studio.container(key="soundtrack_edit_studio"):
            st.subheader("Track mixer")
            st.caption(f"The editor loads the first {MAX_SECONDS} seconds of each source. Trimming keeps clips in scene time.")
            try:
                picture, meta = _picture(state, video_bytes, video_info)
                if meta and meta.get("error"):
                    meta = None
                _import_panel(state, prefix, completed, sample_audio, opened, picture, meta)
                tracks = state["tracks"]
                if not tracks:
                    return
                if state["picture"] and (not meta or meta["id"] != state["picture"]):
                    st.warning("This edit was made against different footage. Open its original clip for a video preview.")
                    picture, meta = None, None
                monitor = st.empty()
                timeline = st.container()
                for index, track in enumerate(tracks):
                    tracks[index] = _track_controls(
                        state, prefix, track, state["sources"][track.source_id], expanded=index == 0,
                    )
                with timeline:
                    _timeline(tracks)
                _outputs(state, prefix, picture, meta, monitor)
            except (EditError, PreviewError) as error:
                st.error(str(error))
            except OSError:
                st.error("The demo media could not be loaded. Try adding a playable audio file.")
