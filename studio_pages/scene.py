"""Step one: scene, prompt enhancement, references and editable prompt."""
import inspect
from contextlib import nullcontext
import streamlit as st
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.mood import suggest_mood_from_scene
from mvp.prompts import (
    INTENSITY_LEVELS, analyze_scene_direction, build_prompt,
    resolve_mood_text, validate_prompt,
)
from studio_state import inputs, change_field, set_prompt


def _mood_input(column, state, project_id):
    """One input for presets and personal descriptions; preserve backend format."""
    presets = ['Tense', 'Calm', 'Melancholic', 'Joyful', 'Urgent']
    current = state.get('custom_mood', '') if state.get('mood') == 'Custom' else state.get('mood', 'Tense')
    current = str(current or '').strip()
    if 'accept_new_options' in inspect.signature(st.selectbox).parameters:
        options = list(presets)
        if current and current not in options:
            options.append(current)
        selected = column.selectbox(
            'How should it feel?', options,
            index=options.index(current) if current in options else None,
            key=f'{project_id}_brief_mood_choice',
            accept_new_options=True,
            placeholder='Choose a mood or type your own',
            help='Choose a preset, or type a mood such as bittersweet or quietly hopeful and press Enter.',
        )
    else:
        # Older Streamlit versions still get one editable, fully functional field.
        selected = column.text_input(
            'How should it feel?', value=current,
            key=f'{project_id}_brief_mood_text',
            placeholder='e.g. calm, tense, bittersweet, quietly hopeful',
            help='Enter any mood. You can use calm, tense, melancholic, joyful, urgent, or your own words.',
        )
    selected = str(selected or '').strip()
    preset = next((item for item in presets if item.casefold() == selected.casefold()), None)
    return (preset, '') if preset else ('Custom', selected)


def _save_brief(session, project_id, state, values, chosen_ids, *, fresh_prompt=False):
    changed = any(state.get(field) != value for field, value in values.items())
    for field, value in values.items():
        change_field(session, project_id, field, value)
    state['chosen_ids'] = list(chosen_ids)
    if changed or fresh_prompt:
        for key in ('active_parent_version_id', 'active_feedback_text', 'active_feedback_struct', 'retained_preferences'):
            session.pop(key, None)


def _queue_mood(session, project_id, state, hint):
    selected = str(hint.get('preset') or '').strip()
    if not selected:
        raise ValueError('No mood suggestion was found. Choose or type a mood instead.')
    presets = ['Tense', 'Calm', 'Melancholic', 'Joyful', 'Urgent']
    preset = next((item for item in presets if item.casefold() == selected.casefold()), None)
    chosen_ids = list(state['chosen_ids'])
    change_field(session, project_id, 'mood', preset or 'Custom')
    change_field(session, project_id, 'custom_mood', '' if preset else selected)
    state['chosen_ids'] = chosen_ids
    session[f'{project_id}_pending_mood_choice'] = preset or selected
    session[f'{project_id}_mood_suggestion'] = {**hint, 'preset': preset or selected, 'scene': state['scene']}
    for key in ('active_parent_version_id', 'active_feedback_text', 'active_feedback_struct', 'retained_preferences'):
        session.pop(key, None)


def render(project, root, pages):
    pid = project['id']
    session = st.session_state
    state = inputs(session, pid)
    # Apply a suggestion before mounting the mood widget, never after it.
    pending = session.pop(f'{pid}_pending_mood_choice', None)
    if pending is not None:
        session[f'{pid}_brief_mood_choice'] = pending
        session[f'{pid}_brief_mood_text'] = pending
    reference_key = f'{pid}_prompt_references'
    reference_state = session.get(reference_key) or {'context': None, 'records': [], 'revision': 0}
    matches = reference_state['records']
    lookup = {row['id']: row for row in matches}
    has_prompt = state['prompt'] is not None

    editing_prompt = bool(session.get(f'{pid}_prompt_edit_mode'))
    if session.pop(f'{pid}_sync_brief_for_edit', False):
        for field, widget in [('scene', 'scene'), ('audio_type', 'audio_type'), ('duration', 'duration'),
                              ('intensity', 'intensity'), ('enhancement_notes', 'notes')]:
            session[f'{pid}_brief_{widget}'] = state[field]
        selected_mood = state.get('custom_mood', '') if state['mood'] == 'Custom' else state['mood']
        session[f'{pid}_brief_mood_choice'] = selected_mood
        session[f'{pid}_brief_mood_text'] = selected_mood
    if editing_prompt:
        st.header('Edit your soundtrack prompt')
        source = session.get(f'{pid}_edit_prompt_context', 'your selected soundtrack')
        st.caption(f'Revising {source}. Edit the instructions below, then return to Generate audio to hear another version.')
        st.info('Your existing audio is kept. Editing this prompt does not generate new audio.')
    else:
        st.header('1. Describe your scene')
        st.caption('Describe your scene → create an editable prompt → continue to audio generation.')
    if notice := session.pop('_revision_notice', None):
        st.success(notice)
    brief_container = st.expander('Change scene settings (optional)', expanded=False) if editing_prompt else nullcontext()
    with brief_container:
        with st.form(f'{pid}_scene_brief', enter_to_submit=False):
            scene = st.text_area(
                'Describe the scene and the sound you want', value=state['scene'], height=135,
                key=f'{pid}_brief_scene',
                help='Include the setting, action, and any sounds to include or avoid.',
                placeholder='A quiet city street at night. Gentle piano, a reflective mood, no vocals or traffic effects.',
            )
            mood_col, type_col = st.columns(2)
            mood, custom_mood = _mood_input(mood_col, state, pid)
            with mood_col:
                suggest = st.form_submit_button(
                    'Suggest a mood',
                    help='Use your scene description to fill the mood field. You can change the suggestion.',
                )
                hint = session.get(f'{pid}_mood_suggestion')
                if hint and hint.get('scene') == scene:
                    current = custom_mood if mood == 'Custom' else mood
                    if hint['preset'] == current:
                        st.caption(f"Suggested: {hint['preset']}. You can choose a different mood.")
            types = ['Ambience', 'Sound effect', 'Instrumental music']
            kind = type_col.selectbox(
                'What would you like to create?', types, index=types.index(state['audio_type']),
                key=f'{pid}_brief_audio_type',
                help='Ambience: a background environment. Sound effect: a particular event. Instrumental music: a musical soundtrack.',
            )
            duration = st.slider('How long should the audio be? (seconds)', 5, 20, int(state['duration']),
                                 key=f'{pid}_brief_duration')
            with st.expander('Fine-tune the sound (optional)', expanded=bool(session.get(f'{pid}_references_notice'))):
                intensity = st.selectbox('Intensity', [0, 1, 2], index=state.get('intensity', 1),
                                         format_func=lambda value: INTENSITY_LEVELS[value], key=f'{pid}_brief_intensity')
                notes = st.text_input('Anything to emphasize or avoid?', value=state.get('enhancement_notes', ''),
                                      placeholder='e.g. gentle piano, steady rain, no sudden loud sounds',
                                      key=f'{pid}_brief_notes')
                st.markdown('**Need sound ideas?**')
                st.caption('Find optional text references, select useful ideas, then create your prompt.')
                find = st.form_submit_button('Find sound ideas')
                ids_key = f"{pid}_reference_ids_{reference_state['revision']}"
                if matches:
                    if ids_key not in session:
                        session[ids_key] = [identity for identity in state['chosen_ids'] if identity in lookup]
                    else:
                        session[ids_key] = [identity for identity in session[ids_key] if identity in lookup]
                    chosen_ids = st.multiselect(
                        'Ideas to include', list(lookup), key=ids_key,
                        format_func=lambda identity: lookup[identity]['description'],
                    )
                    st.caption('References are matched by shared words. Include only ideas that fit your scene.')
                else:
                    chosen_ids = []
            if has_prompt:
                st.caption('Updating the prompt replaces your manual edits below.')
            create = st.form_submit_button(
                'Update prompt from scene' if has_prompt else 'Create prompt',
                type='secondary' if has_prompt else 'primary',
            )
            st.caption('This prepares text instructions. Audio is created on the next page.')

    values = dict(scene=scene, mood=mood, audio_type=kind, duration=duration,
                  custom_mood=custom_mood, intensity=intensity, enhancement_notes=notes)
    reference_context = (scene, kind)
    chosen = [lookup[identity] for identity in chosen_ids if identity in lookup]
    if reference_state['context'] != reference_context:
        chosen_ids, chosen = [], []
    if create or find or suggest:
        _save_brief(session, pid, state, values, chosen_ids, fresh_prompt=bool(create))
    if suggest:
        try:
            if not scene.strip():
                raise ValueError('Describe your scene first, then ask for a mood suggestion.')
            _queue_mood(session, pid, state, suggest_mood_from_scene(scene))
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if find:
        try:
            if not scene.strip():
                raise ValueError('Describe your scene first so we can find related sounds.')
            records = load_sound_descriptions(root / 'data/sound_descriptions.csv')
            found = retrieve_examples(scene, records, kind)
            session[reference_key] = {
                'context': reference_context, 'records': found,
                'revision': reference_state['revision'] + 1,
            }
            state['chosen_ids'] = []
            session[f'{pid}_references_notice'] = (
                'Sound ideas are ready in Fine-tune the sound. Select any you want, then create or update your prompt.'
                if found else 'No related references found. You can still create a prompt directly.'
            )
            st.rerun()
        except (OSError, ValueError) as error:
            st.error(f'Could not find sound ideas: {error}')
    if notice := session.pop(f'{pid}_references_notice', None):
        st.info(notice)
    if create:
        try:
            if not scene.strip():
                raise ValueError('Add a scene description before creating your prompt.')
            resolve_mood_text(mood, custom_mood)
            with st.spinner('Turning your scene into audio instructions…'):
                draft = build_prompt(scene, mood, kind, duration, chosen,
                                     custom_mood=custom_mood, intensity=intensity, enhancement_notes=notes)
            set_prompt(session, pid, draft)
            session[f'{pid}_scroll_to_prompt'] = True
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if state['prompt'] is None:
        return

    prompt_heading = 'Edit audio instructions' if editing_prompt else 'Your soundtrack prompt'
    st.html(f'<h2 id="review-prompt">{prompt_heading}</h2>')
    st.caption('Review the audio instructions below. Edit anything you want before continuing.')
    key = f'{pid}_studio_prompt_editor'
    session[key] = state['prompt']
    def edited():
        set_prompt(session, pid, session[key])
    st.text_area('Audio instructions', key=key, height=210, on_change=edited)
    validation = validate_prompt(state['prompt'], state['duration'])
    for message in validation['errors']:
        st.error(message)
    for message in validation.get('warnings', []):
        st.warning(message)
    try:
        direction = analyze_scene_direction(state['scene'], state['audio_type'])
    except ValueError:
        direction = {'clarifications': [], 'exclusions': []}
    if direction['clarifications'] or direction['exclusions']:
        with st.expander('Suggestions to refine your prompt (optional)', expanded=False):
            for note in direction['clarifications']:
                st.caption(f'• {note}')
            if direction['exclusions']:
                st.caption(f"Sounds to avoid: {', '.join(direction['exclusions'])}")
    continue_label = 'Return to Generate audio →' if editing_prompt else 'Continue to Generate audio →'
    if st.button(continue_label, type='primary', disabled=not validation['valid'], key=f'{pid}_continue_generate'):
        session[f'{pid}_prompt_edit_mode'] = False
        if editing_prompt:
            if session.get('active_parent_version_id') and not session.get('active_feedback_text'):
                session['active_feedback_text'] = 'Manually edited the soundtrack prompt.'
            session['_revision_notice'] = 'Updated prompt ready. Choose Generate next version to create the audio.'
        st.switch_page(pages['generate'])
    st.caption('Continue uses the reviewed instructions above. Audio generation starts on the next page when you choose Generate audio.')
    if session.pop(f'{pid}_scroll_to_prompt', False):
        st.html('''<script>(()=>{const jump=()=>{const el=document.getElementById('review-prompt');
          if(el)el.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});};
          requestAnimationFrame(()=>setTimeout(jump,150));})();</script>''', unsafe_allow_javascript=True)
