"""Step three combines a chosen soundtrack and uploaded/example footage."""
import streamlit as st
from audio_catalog import audio_records, audio_name, choose_audio
from audio_playback import play_audio
from studio_state import inputs, set_video, clear_video
from video_preview_ui import inspect_uploaded_video, show_video_preview


def render(project, root, pages):
    state = inputs(st.session_state, project['id'])
    st.header('3. Preview & export')
    st.caption('Choose a soundtrack and a video. Combine them into one playable MP4, then download your finished preview.')
    video_col, audio_col = st.columns([1.1, 1])
    with video_col:
        st.subheader('Video')
        upload_key = f"_preview_upload_{project['id']}_{state['upload_revision']}"
        def uploaded():
            clip = st.session_state.get(upload_key)
            set_video(st.session_state, project['id'], clip.getvalue() if clip else None, clip.name if clip else None)
        st.file_uploader('Upload video (MP4)', type=['mp4'], key=upload_key, on_change=uploaded)
        if st.button('Use example video'):
            try:
                set_video(st.session_state, project['id'], (root / 'examples/demo_video.mp4').read_bytes(), 'Example nighttime scene.mp4')
                state['upload_revision'] += 1
            except OSError: st.error('The example video file is unavailable.')
        if state['video']:
            st.caption(f"Selected: {state['video_name']}")
            st.video(state['video'])
            st.caption('Footage only. The soundtrack is added when you combine below.')
            if st.button('Remove video'):
                clear_video(st.session_state, project['id'])
                st.rerun()
    selected = None
    with audio_col:
        st.subheader('Soundtrack')
        records = audio_records(st.session_state, project['id'])
        if records:
            keys = list(records)
            key = 'preview_selected_audio'
            if st.session_state.get(key) not in records:
                st.session_state[key] = keys[0]
            chosen = st.selectbox('Audio to combine', keys, key=key, format_func=lambda i: audio_name(records[i]))
            selected = records[chosen]
            choose_audio(st.session_state, selected, project['id'])
            play_audio(selected)
        else:
            st.info('Generate audio, upload an existing soundtrack on Generate audio, or open saved project audio in the sidebar.')
            st.page_link(pages['generate'], label='Generate or add audio')
    info = inspect_uploaded_video(state['video'])
    if selected and state['video']:
        st.divider()
        show_video_preview(state['video'], selected['data'], project, 'selected', video_info=info, request=selected)
    elif not state['video']:
        st.info('Upload a video or choose Use example video to build your combined preview.')
    with st.expander('Optional: edit or compare soundtracks'):
        st.page_link(pages['edit'], label='Open soundtrack editor')
        st.page_link(pages['compare'], label='Compare versions')
