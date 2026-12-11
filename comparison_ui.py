"""Member 3: one project library, multiple versions, A/B playback, and selection."""
from pathlib import Path
from hashlib import sha256
import math

import streamlit as st

from audio_playback import play_audio
from cloud_storage import list_media, load_media, save_audio, update_audio_metadata
from audio_metadata import version_metadata
from comparison_state import workspace, remember_version, preview_identity, choose_version, soundtrack_options, rename_version
from firebase_backend import get_project, _clients
from media_autosave import autosave_media
from download_ui import download_file
from comparison_player.player import render_player
from scene_preview import PreviewError, create_preview, probe_video_metadata

ROOT = Path(__file__).resolve().parent


def remember_completed(project, result):
    return remember_version(workspace(st.session_state, project["id"]), result)


def _commit_version_name(project_id, version_id, widget_key):
    """Streamlit runs this callback before rebuilding headings and picker labels."""
    state = st.session_state.get('comparison_workspace') or {}
    if state.get('project_id') != project_id or version_id not in state.get('versions', {}):
        return
    errors = state.setdefault('rename_errors', {})
    try:
        name = rename_version(st.session_state, project_id, version_id, st.session_state[widget_key])
    except ValueError as error:
        errors[version_id] = str(error)
        st.session_state[widget_key] = state['versions'][version_id]['name']
    else:
        errors.pop(version_id, None)
        st.session_state[widget_key] = name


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
        st.caption("Choose two to four soundtracks, hear them with the same video, and pick the one that fits. Your selection saves automatically.")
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

        # The project's metadata loads automatically. Only selected files are
        # downloaded, and each backend call still checks project ownership.
        index = st.session_state.get('_comparison_library_index')
        if st.session_state.get('firebase_session') and (not index or index['project_id'] != project['id']):
            try:
                records = list_media(st.session_state['firebase_session'], project['id'], kind='audio', limit=100)
                index = {'project_id': project['id'], 'records': records}
                st.session_state['_comparison_library_index'] = index
            except Exception:
                st.warning('Saved soundtracks could not be loaded. Audio already open in this visit is still available.')
                if st.button('Retry loading soundtracks', key='comparison_load_library'):
                    st.rerun()
        library = {record['id']: record for record in (index or {}).get('records', [])}
        if st.session_state.get('firebase_session') and st.button('Refresh soundtrack list', key='comparison_refresh'):
            st.session_state.pop('_comparison_library_index', None)
            st.rerun()
        with st.expander('Upload other soundtracks (optional)'):
            st.caption('Already made music elsewhere? Add those files here. Generated versions in this project are available automatically.')
            uploads = st.file_uploader('Upload soundtracks to compare', type=['mp3', 'wav', 'm4a', 'ogg', 'flac'],
                                       accept_multiple_files=True, key='comparison_uploads')
            mime = {'.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4',
                    '.ogg': 'audio/ogg', '.flac': 'audio/flac'}
            for upload in uploads or []:
                if upload.size > 25 * 1024 * 1024:
                    st.warning(f'{upload.name}: use audio no larger than 25 MB.')
                elif upload.size:
                    record = {'data': upload.getvalue(), 'filename': upload.name,
                        'mime': mime[Path(upload.name).suffix.lower()], 'source': 'uploaded'}
                    if st.session_state.get('firebase_session'):
                        autosave_media(project, record, key='retry_comparison_upload_' + sha256(record['data']).hexdigest()[:16])
                    remember_version(state, record)

        if allow_demo and st.button("Try comparison demo · no credits", key="comparison_demo"):
            try:
                demo_video = (ROOT / "examples/demo_video.mp4").read_bytes()
                demos = [(ROOT / f"examples/demo_audio_{label}.m4a").read_bytes() for label in "AB"]
                for label, data in zip("AB", demos):
                    remember_version(state, {"data": data, "filename": f"demo_audio_{label}.m4a",
                        "name": f"Demo direction {label}", "mime": "audio/mp4", "source": "sample"})
                state["demo_video"] = demo_video
            except OSError:
                st.error("Example media is missing. Add examples/demo_video.mp4 and the saved A/B audio, or use your own files.")
        if allow_demo:
            st.caption("The demo uses prerecorded audio and adds to your tray without replacing your work.")

        versions = state['versions']
        # One picker includes open takes and saved files, without a separate
        # Load/Add step. A saved ID avoids listing the same take twice.
        options = soundtrack_options(state, library)
        if not options:
            st.info('Generate two soundtrack versions, or upload your own audio above, to compare them.')
            return
        moods = sorted({v.get('mood') or 'Unspecified' for v in options.values()})
        mood = 'All moods'
        if len(moods) > 1:
            if st.session_state.get('comparison_mood_filter', 'All moods') not in ['All moods'] + moods:
                st.session_state.pop('comparison_mood_filter', None)
            mood = st.selectbox('Filter by mood', ['All moods'] + moods, key='comparison_mood_filter')
        visible = [i for i, v in options.items() if mood == 'All moods' or (v.get('mood') or 'Unspecified') == mood]
        key = 'comparison_tray'
        if key in st.session_state:
            st.session_state[key] = [i for i in st.session_state[key] if i in visible]
        label = lambda i: (options[i].get('name') or options[i].get('version_name') or options[i]['filename']) + ' · ' + (options[i].get('mood') or 'Unspecified')
        if len(visible) == 1:
            selected = visible[:]
            st.caption('Available soundtrack: ' + label(selected[0]))
            st.info('Create another version on Review & generate, or upload another soundtrack above, to compare two options.')
        else:
            selected = st.multiselect('Soundtracks to compare (choose 2–4)', visible,
                default=visible[:4] if key not in st.session_state else None,
                format_func=label, max_selections=4, key=key)
        chosen = []
        seen_versions = set()
        for option in selected:
            record = options[option]
            if not record.get('data'):
                try:
                    record = load_media(st.session_state['firebase_session'], project['id'], record['id'])
                except Exception:
                    st.warning('A selected soundtrack could not be opened. Choose another file or refresh the list to retry.')
                    continue
            identity = remember_version(state, record)
            # Two selected library/open references may resolve to one recording.
            # Render it once; duplicate cards would reuse the same widget keys.
            if identity not in seen_versions:
                seen_versions.add(identity)
                chosen.append(identity)
        if not chosen:
            st.info('Choose soundtracks above to listen and compare.')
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
                            name_key = f'version_name_{project["id"]}_{i}'
                            st.session_state.setdefault(name_key, version['name'])
                            st.text_input('Version name', key=name_key, max_chars=100,
                                on_change=_commit_version_name, args=(project['id'], i, name_key))
                            if error := state.get('rename_errors', {}).get(i):
                                st.error(error)
                            st.write(version.get("prompt") or "No saved prompt for this audio.")
                            if version.get("parent_version_id"):
                                st.caption(f"Revised from: {version['parent_version_id']}")
                            if version.get("feedback"):
                                st.write("Revision request:", version["feedback"])
                            if st.session_state.get('firebase_session'):
                                version['version_name'] = version['name']
                                autosave_media(project, version, key=f'retry_comparison_name_{i}')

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
                length = st.slider("Video comparison length (seconds)", 1, maximum, min(10, maximum),
                                   key=f"comparison_length_{clip_id[:12]}") if maximum > 1 else 1
                st.caption("Uses your uploaded clip" if video_bytes else "Uses the example clip")
                st.caption("Each selected soundtrack is combined with the same video segment. The soundtrack replaces the video’s original sound; shorter tracks end in silence.")
                if st.button("Combine soundtracks with video", type="primary"):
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
                    st.info("Choose Combine soundtracks with video to create a video preview for each selected soundtrack. No new audio is generated.")
            except PreviewError as error:
                st.error(str(error))
        else:
            st.caption("Upload a video above or try the demo for A/B switching at the same scene position. Audio-only playback is available now.")

        favorite = st.radio("Which soundtrack fits best?", [None] + chosen,
            format_func=lambda i: "Not decided yet" if i is None else versions[i]["name"],
            index=next((n for n, i in enumerate([None] + chosen)
                        if i and versions[i].get('id') == project.get('preferred_media_id')), 0),
            key="comparison_favorite_" + "_".join(i[:8] for i in chosen))
        if favorite:
            choose_version(state, favorite)
            winner = versions[favorite]
            st.success(f"Selected: {winner['name']}")
            download_file(st, 'Download selected soundtrack', winner['data'],
                file_name=winner['filename'], mime=winner['mime'],
                key='comparison_download', identity=(project['id'], favorite),
                suggested_name=winner.get('name') or winner.get('version_name'))
            choice_signature = (favorite, winner['name'])
            if st.session_state.get('firebase_session') and state.get('saved_choice_signature') != choice_signature:
                failed = state.get('failed_choice_signature') == choice_signature
                retry = st.button('Retry saving selection', key='comparison_retry_choice') if failed else False
                if not failed or retry:
                    try:
                        state['saved_choice'] = save_choice(st.session_state['firebase_session'], project['id'], winner)
                        state['saved_choice_signature'] = choice_signature
                        state.pop('failed_choice_signature', None)
                        st.session_state.pop('saved_media_index', None)
                    except Exception:
                        state['failed_choice_signature'] = choice_signature
                if state.get('failed_choice_signature') == choice_signature:
                    st.warning('Your selection is available in this visit, but its automatic save could not be confirmed. Use Retry saving selection to try again.')
                    if not failed:
                        st.button('Retry saving selection', key='comparison_retry_choice')
            letter = next(letter for letter, i in labels.items() if i == favorite)
            if letter in previews:
                download_file(st, 'Download selected video preview', previews[letter],
                    file_name='scenesound_selected_preview.mp4', mime='video/mp4',
                    key='download_comparison_video', identity=(project['id'], favorite))
                if st.session_state.get('firebase_session'):
                    autosave_media(project, {'data': previews[letter], 'filename': 'scenesound_selected_preview.mp4',
                        'mime': 'video/mp4', 'prompt': winner.get('prompt', ''), 'source': 'selected_preview'},
                        key='comparison_retry_video', kind='video')
