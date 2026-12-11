"""Member 3: one project library, multiple versions, A/B playback, and selection."""
from pathlib import Path
from hashlib import sha256
import math

import streamlit as st

from audio_playback import play_audio
from cloud_storage import list_media, load_media, save_audio, update_audio_metadata
from audio_metadata import version_metadata
from comparison_state import workspace, remember_version, preview_identity, choose_version
from firebase_backend import get_project, _clients
from media_ui import save_video_button
from prototype3_comparison.player import render_player
from scene_preview import PreviewError, create_preview, probe_video_metadata

ROOT = Path(__file__).resolve().parent


def remember_completed(project, result):
    return remember_version(workspace(st.session_state, project["id"]), result)


def save_choice(session, project_id, version):
    """Save through the shared owner-checked API, then persist the preferred ID.

    Never store media bytes or caller-provided object paths in a project record.
    Repeating this action uses the same content-addressed media record.
    """
    details = version_metadata(version)
    if version.get("id"):
        media_id = update_audio_metadata(session, project_id, version["id"], details)
    else:
        media_id = save_audio(session, project_id, version["data"],
                              filename=version["filename"], mime=version["mime"],
                              prompt=version.get("prompt", ""), duration=version.get("duration"),
                              source=version.get("source", "uploaded"), metadata=details)
    get_project(session, project_id)
    _, db = _clients()
    db.collection("projects").document(project_id).update({
        "preferred_media_id": media_id, "preferred_version_name": version.get("name", version["filename"]),
    })
    version["id"] = media_id
    version["version_name"] = details.get("version_name", version["filename"])
    return media_id


def show_comparison(project, video_bytes=None, *, allow_demo=True):
    state = workspace(st.session_state, project["id"])
    with st.container(key="comparison_panel"):
        st.html('<h2 id="compare">Compare &amp; export</h2>')
        st.caption("Keep iterations together. Compare up to four soundtracks against the same scene, then save your choice.")
        for key in ("audio_result",):
            if st.session_state.get(key):
                remember_version(state, st.session_state[key])
        # Member 1's iteration branch uses this existing record contract.
        for result in st.session_state.get("audio_versions", []):
            if result.get("data") and result.get("status", "completed") == "completed":
                remember_version(state, result)
        opened = st.session_state.get("opened_saved_media")
        if opened and opened.get("project_id") == project["id"] and opened.get("kind") == "audio":
            remember_version(state, opened)

        with st.expander("Add versions · saved project files or uploads"):
            if st.button("Load project soundtracks", key="comparison_load_library"):
                try:
                    records = list_media(st.session_state["firebase_session"], project["id"], kind="audio")
                    state["library"] = {record["id"]: record for record in records}
                except Exception:
                    st.error("Your project soundtracks could not be loaded. Try again.")
            library = state.get("library", {})
            if library:
                valid = set(library)
                key = "comparison_library_selection"
                if key in st.session_state:
                    st.session_state[key] = [v for v in st.session_state[key] if v in valid]
                if len(library) == 1:
                    saved_ids = list(library)
                    st.caption(f"Available: {library[saved_ids[0]].get('version_name') or library[saved_ids[0]]['filename']}")
                else:
                    saved_ids = st.multiselect("Saved audio to compare", list(library),
                        format_func=lambda i: f"{library[i].get('version_name') or library[i]['filename']} · {library[i].get('mood') or 'Unspecified'} · {i[:6]}", key=key, max_selections=4)
                if st.button("Add saved versions", disabled=not saved_ids):
                    # Each load rechecks project ownership in the shared backend.
                    for media_id in saved_ids:
                        try:
                            with st.spinner("Opening saved soundtrack…"):
                                saved = load_media(st.session_state["firebase_session"], project["id"], media_id)
                            if media_id == project.get("preferred_media_id"):
                                saved["name"] = project.get("preferred_version_name") or saved["filename"]
                            remember_version(state, saved)
                        except Exception:
                            st.error("A saved soundtrack could not be opened. Try again.")
            elif "library" in state:
                st.info("No saved audio in this project yet. Generate, upload, or try the demo below.")
            uploads = st.file_uploader("Add audio versions", type=["mp3", "wav", "m4a", "ogg", "flac"],
                                       accept_multiple_files=True, key="comparison_uploads")
            mime = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
                    ".ogg": "audio/ogg", ".flac": "audio/flac"}
            for upload in uploads:
                if upload.size > 25 * 1024 * 1024:
                    st.warning(f"{upload.name}: use audio no larger than 25 MB.")
                elif upload.size:
                    remember_version(state, {"data": upload.getvalue(), "filename": upload.name,
                        "mime": mime[Path(upload.name).suffix.lower()], "source": "uploaded"})

        if allow_demo and st.button("Try comparison demo · no credits", key="comparison_demo"):
            try:
                demo_video = (ROOT / "examples/demo_video.mp4").read_bytes()
                demos = [(ROOT / f"examples/demo_audio_{label}.m4a").read_bytes() for label in "AB"]
                for label, data in zip("AB", demos):
                    remember_version(state, {"data": data, "filename": f"demo_audio_{label}.m4a",
                        "name": f"Demo direction {label}", "mime": "audio/mp4", "source": "sample"})
                state["demo_video"] = demo_video
            except OSError:
                st.error("Demo media is missing. Add your own clip and soundtracks instead.")
        if allow_demo:
            st.caption("The demo uses prerecorded audio and adds to your tray without replacing your work.")

        versions = state["versions"]
        if not versions:
            st.info("Generate a soundtrack, load saved audio, or try the demo to start comparing.")
            return
        moods = sorted({v["mood"] for v in versions.values()})
        if len(moods) > 1:
            if st.session_state.get("comparison_mood_filter", "All moods") not in ["All moods"] + moods:
                st.session_state["comparison_mood_filter"] = "All moods"
            mood = st.selectbox("Browse by mood", ["All moods"] + moods, key="comparison_mood_filter")
        else:
            # Do not apply a stale filter while the only available mood changes.
            mood = "All moods"
            st.session_state.pop("comparison_mood_filter", None)
        visible = [i for i, v in versions.items() if mood == "All moods" or v["mood"] == mood]
        st.caption(f"{len(versions)} version(s) in this session. Save your choice to keep its name and details with the project.")
        key = "comparison_tray"
        if key in st.session_state:
            st.session_state[key] = [i for i in st.session_state[key] if i in visible]
        if len(visible) == 1:
            chosen = visible[:]
            st.session_state[key] = chosen
        else:
            chosen = st.multiselect("Versions on screen (up to four)", visible,
                default=visible[:4] if key not in st.session_state else None,
                format_func=lambda i: f"{versions[i]['name']} · {i[:6]}", max_selections=4, key=key)
        if not chosen:
            st.info("Select at least one version to inspect and export it.")
            return
        labels = {letter: i for letter, i in zip("ABCD", chosen)}
        with st.container(key="comparison_cards"):
            for row in range(0, len(chosen), 2):
                for col, (letter, i) in zip(st.columns(2), list(labels.items())[row:row + 2]):
                    with col:
                        version = versions[i]
                        st.subheader(f"{letter} · {version['name']}")
                        st.caption(f"{version['mood']} · {version.get('source', 'saved audio')}")
                        play_audio(version)
                        with st.expander(f"Details & name · {letter}"):
                            version["name"] = st.text_input("Version name", value=version["name"], key=f"version_name_{i}", max_chars=100)
                            st.write(version.get("prompt") or "No saved prompt for this audio.")
                            if version.get("parent_version_id"):
                                st.caption(f"Revised from: {version['parent_version_id']}")
                            if version.get("feedback"):
                                st.write("Revision request:", version["feedback"])
                            st.caption("To keep a name change, select this version below and choose Save choice to project.")

        clip = video_bytes or (state.get("demo_video") if allow_demo else None)
        previews = {}
        if clip:
            try:
                if len(clip) > 100 * 1024 * 1024:
                    raise PreviewError("Use a video no larger than 100 MB for comparison.")
                clip_id = sha256(clip).hexdigest()
                if state.get("clip_id") != clip_id:
                    state["clip_info"] = probe_video_metadata(clip)
                    state["clip_id"] = clip_id
                    state["previews"] = {}
                maximum = min(30, math.floor(state["clip_info"]["duration"]))
                if maximum < 1:
                    raise PreviewError("Choose a clip at least one second long.")
                length = st.slider("Comparison preview length (seconds)", 1, maximum, min(10, maximum),
                                   key=f"comparison_length_{clip_id[:12]}") if maximum > 1 else 1
                st.caption("Uses your uploaded clip" if video_bytes else "Uses the example clip")
                st.caption("Both versions use the same duration and full soundtrack volume. Original clip audio is replaced. Shorter soundtracks end in silence.")
                if st.button("Build comparison previews", type="primary"):
                    # Only the explicit build action performs media work. Changing
                    # selection, playback, or downloads never starts generation.
                    for i in chosen:
                        identity = preview_identity(clip, versions[i], length)
                        if identity not in state["previews"]:
                            with st.spinner(f"Preparing {versions[i]['name']}…"):
                                state["previews"][identity] = create_preview(clip, versions[i]["data"], length)
                    keep = {preview_identity(clip, versions[i], length) for i in chosen}
                    state["previews"] = {k: v for k, v in state["previews"].items() if k in keep}
                previews = {letter: state["previews"][preview_identity(clip, versions[i], length)]
                            for letter, i in labels.items() if preview_identity(clip, versions[i], length) in state["previews"]}
                if previews:
                    render_player(previews, {letter: versions[i]["name"] for letter, i in labels.items()})
                if len(previews) < len(chosen):
                    st.info("Build previews for the selected versions to compare them against the same moment in your scene.")
            except PreviewError as error:
                st.error(str(error))
        else:
            st.caption("Upload a video above or try the demo for A/B switching at the same scene position. Audio-only playback is available now.")

        favorite = st.radio("Which soundtrack fits best?", [None] + chosen,
            format_func=lambda i: "Not decided yet" if i is None else versions[i]["name"],
            key="comparison_favorite_" + "_".join(i[:8] for i in chosen))
        if favorite:
            choose_version(state, favorite)
            winner = versions[favorite]
            st.success(f"Selected: {winner['name']}")
            st.download_button("Download selected soundtrack", winner["data"],
                file_name=winner["filename"], mime=winner["mime"], key="comparison_download")
            if st.button("Save choice to project", key="comparison_save_choice"):
                try:
                    media_id = save_choice(st.session_state["firebase_session"], project["id"], winner)
                    state["saved_choice"] = media_id
                    st.session_state.pop("saved_media_index", None)
                    st.success("Soundtrack and project choice saved.")
                except Exception:
                    st.error("Your choice could not be confirmed. Retry the same choice; the audio save is safe to repeat.")
            letter = next(letter for letter, i in labels.items() if i == favorite)
            if letter in previews:
                st.download_button("Download selected video preview", previews[letter],
                    file_name="scenesound_selected_preview.mp4", mime="video/mp4")
                save_video_button(project, previews[letter], filename="scenesound_selected_preview.mp4",
                                  key="comparison_save_video", prompt=winner.get("prompt", ""), source="selected_preview")
        preferred = state.get("saved_choice") or project.get("preferred_media_id")
        if preferred:
            st.caption(f"Saved project choice: {preferred[:8]}. Load project soundtracks above to reopen it.")
