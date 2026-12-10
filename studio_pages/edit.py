"""Optional soundtrack editor and actions for completed edited mixes."""
import streamlit as st
from audio_catalog import choose_audio, audio_name
from audio_playback import play_audio


def render(project, root, pages):
    st.header('Soundtrack editor')
    st.caption('Optional: trim, fade, layer and organize your soundtracks. Play the mix with your footage, then export audio or video.')
    st.caption('Choose Save version to make your mix available for preview and download below. Use Save WAV to project to keep it after signing out.')


def result_actions(project, pages):
    versions = st.session_state.get('edited_audio_versions', [])
    if not versions: return
    mix = versions[-1]
    if mix.get('project_id') != project['id']: return
    st.subheader(f"Latest edited mix · {audio_name(mix)}")
    play_audio(mix)
    st.download_button('Download edited audio', mix['data'], file_name=mix['filename'], mime=mix['mime'], key='edited_audio_download')
    if st.button('Preview this mix with video'):
        choose_audio(st.session_state, mix, project['id'])
        st.session_state.pop('preview_selected_audio', None)
        st.switch_page(pages['preview'])
    st.caption('The editor’s Export menu also prepares audio-only downloads or a combined MP4. Use Preview & export to choose different footage.')
