"""Step two: explicit generation, audio playback and original-audio download."""
import streamlit as st
from pathlib import Path
from generation_ui import generation_controls
from comparison_ui import remember_completed
from studio_state import inputs, signature, set_prompt
from mvp.prompts import validate_prompt
from audio_catalog import choose_audio, audio_name
from audio_playback import play_audio
from media_autosave import autosave_media
from download_ui import download_file
from studio_pages.revisions import (
    history, remember_version, complete_revision, begin_prompt_edit, render as revision_controls,
)


def existing_audio_controls(project, pages):
    """Optional import path before prompt/generation controls; no model call."""
    with st.expander('Use existing audio instead (optional)'):
        st.caption('Open saved audio from Project library in the sidebar, or upload a soundtrack you already have.')
        uploaded = st.file_uploader('Upload audio', type=['mp3', 'wav', 'm4a', 'ogg', 'flac'], key='existing_audio_upload')
        if uploaded and uploaded.size <= 25 * 1024 * 1024:
            mime = {'.mp3':'audio/mpeg','.wav':'audio/wav','.m4a':'audio/mp4','.ogg':'audio/ogg','.flac':'audio/flac'}
            record = {'data': uploaded.getvalue(), 'filename': uploaded.name,
                      'mime': mime[Path(uploaded.name).suffix.lower()], 'source': 'uploaded', 'project_id': project['id']}
            autosave_media(project, record, key='retry_existing_audio_save')
            st.session_state['studio_uploaded_audio'] = record
            choose_audio(st.session_state, record, project['id'])
            play_audio(record)
        elif uploaded:
            st.error('Choose audio no larger than 25 MB.')
        saved = st.session_state.get('opened_saved_media')
        if saved and saved.get('kind') == 'audio' and saved.get('project_id') == project['id']:
            st.write(audio_name(saved))
            play_audio(saved)
            if st.button('Use this saved soundtrack'):
                choose_audio(st.session_state, saved, project['id'])
                st.success('Selected for Preview & export.')


def render(project, root, pages):
    state = inputs(st.session_state, project['id'])
    history(project)
    complete_revision(project, state, st.session_state.get('audio_result'))
    revising = bool(st.session_state.get('active_parent_version_id'))
    st.header('2. Review your prompt & generate audio')
    st.caption('Review and edit your audio instructions, then choose Generate audio when ready.')
    existing_audio_controls(project, pages)
    if notice := st.session_state.pop('_revision_notice', None):
        st.success(notice)
    if revising:
        if context := st.session_state.get(f"{project['id']}_edit_prompt_context"):
            st.caption(f'Revising {context}')
        st.info('You are preparing another version. Edit the prompt below, then choose Generate next version. Your previous audio stays available.')
    if state['prompt'] is None:
        st.info('Create a prompt on Describe scene first. You can also use the existing-audio option above.')
        st.page_link(pages['scene'], label='Describe scene')
    else:
        st.html('<h2 id="review-prompt">Your soundtrack prompt</h2>')
        st.caption('These are the instructions for your next audio generation. Edit them directly here.')
        key = f"{project['id']}_generate_prompt"
        if st.session_state.get(key) != state['prompt']:
            st.session_state[key] = state['prompt']
        def edited():
            set_prompt(st.session_state, project['id'], st.session_state[key])
            if st.session_state.get('active_parent_version_id') and not st.session_state.get('active_feedback_text'):
                st.session_state['active_feedback_text'] = 'Manually edited the soundtrack prompt.'
        st.text_area('Audio instructions', key=key, height=220, on_change=edited)
        st.caption(f"{signature(state)[1]} · {state['audio_type']} · {state['duration']} seconds")
        validation = validate_prompt(state['prompt'], state['duration'])
        for warning in validation.get('warnings', []):
            st.warning(warning)
        if st.session_state.pop(f"{project['id']}_scroll_to_prompt", False):
            st.html("""<script>requestAnimationFrame(()=>{const el=document.getElementById('review-prompt');
              if(el)el.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});});</script>""", unsafe_allow_javascript=True)
    with st.container(key='soundtrack_panel'):
        st.caption('Generate uses API credits. Playing or downloading an existing result does not generate again.')
        # Capture a completed result before the job controller can rerun the page.
        remember_version(project, state, st.session_state.get('audio_result'))
        generation_controls(project, state['prompt'], state['duration'], signature(state),
                            parent_version_id=st.session_state.get('active_parent_version_id'),
                            feedback=st.session_state.get('active_feedback_text', ''),
                            generate_label='Generate next version' if revising else 'Generate audio')
        result = st.session_state.get('audio_result')
        if result:
            remember_version(project, state, result)
            remember_completed(project, result)
            st.subheader(audio_name(result))
            play_audio(result)
            if result.get('prompt') and state['prompt'] != result['prompt']:
                st.caption('Playing your last completed version. Generate the updated prompt to hear your changes.')
            download_file(st, 'Download audio', result['data'], file_name=result['filename'],
                mime=result['mime'], key='download_generated_audio', identity=project['id'],
                suggested_name=result.get('name') or result.get('version_name'))
            identity = result.get('generation_id') or result.get('id')
            if st.session_state.get('studio_last_generated') != identity:
                choose_audio(st.session_state, result, project['id'])
                st.session_state['studio_last_generated'] = identity
    revision_controls(project, state, pages=pages)
    if result:
        st.markdown('**What would you like to do next?**')
        retry, use_audio = st.columns(2)
        if retry.button('Edit prompt directly', key=f"{project['id']}_edit_completed_prompt"):
            begin_prompt_edit(project, state, result, pages)
        if use_audio.button('Use this audio with video →', type='primary', key=f"{project['id']}_use_completed_audio"):
            choose_audio(st.session_state, result, project['id'])
            st.session_state.pop('preview_selected_audio', None)
            st.switch_page(pages['preview'])
        if len(history(project)) >= 2:
            st.page_link(pages['compare'], label='Compare your versions →')
    if not result:
        st.page_link(pages['preview'], label='Combine audio + video →')
