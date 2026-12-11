"""Optional soundtrack editor and actions for completed edited mixes."""
import streamlit as st
from audio_catalog import choose_audio, audio_name
from audio_playback import play_audio
from media_autosave import autosave_media
from download_ui import download_file


def render(project, root, pages):
    st.header('Soundtrack editor')
    st.caption('Optional: trim, fade, layer and organize your soundtracks. Play the mix with your footage, then export audio or video.')
    st.caption('Choose Create version to render your edits into an audio file. Completed versions save automatically and appear below for preview and download. Unrendered timeline edits stay in this visit.')


def result_actions(project, pages):
    versions = st.session_state.get('edited_audio_versions', [])
    if not versions: return
    mix = versions[-1]
    if mix.get('project_id') != project['id']: return
    with st.container(border=True, key='edited_download_panel'):
        st.subheader('Download your edited soundtrack')
        st.caption(f"Latest completed version: {audio_name(mix)}. Choose Create version in the editor to include further edits here.")
        autosave_media(project, mix, key='retry_edited_mix_save')
        play_audio(mix)
        download_file(st, 'Download edited audio', mix['data'], file_name=mix['filename'],
            mime=mix['mime'], key='edited_audio_download', identity=project['id'],
            suggested_name=mix.get('name') or mix.get('version_name'),
            type='primary', use_container_width=True)
        if st.button('Preview this mix with video'):
            choose_audio(st.session_state, mix, project['id'])
            st.session_state.pop('preview_selected_audio', None)
            st.switch_page(pages['preview'])
        st.caption('Use Download audio / video at the bottom of the editor to export the current timeline directly. For different footage, open Preview & export.')
