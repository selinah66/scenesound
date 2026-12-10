"""Step one: scene, prompt enhancement, references and editable prompt."""
import streamlit as st
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.mood import suggest_mood_from_scene
from mvp.prompts import (
    INTENSITY_LEVELS, analyze_scene_direction, build_prompt,
    resolve_mood_text, validate_prompt,
)
from studio_state import inputs, change_field, set_prompt


def render(project, root, pages):
    pid = project['id']
    state = inputs(st.session_state, pid)
    st.header('1. Describe your scene')
    st.caption('Describe the sound you want and create a prompt. Add video later on Preview & export.')
    with st.form(f'{pid}_scene_brief', enter_to_submit=False):
        scene = st.text_area('What happens in the scene?', value=state['scene'], height=135, key=f'{pid}_brief_scene')
        mood_col, type_col = st.columns(2)
        moods = ['Tense', 'Calm', 'Melancholic', 'Joyful', 'Urgent', 'Custom']
        types = ['Ambience', 'Sound effect', 'Instrumental music']
        mood = mood_col.selectbox('Mood', moods, index=moods.index(state['mood']) if state['mood'] in moods else 0,
                                  key=f'{pid}_brief_mood')
        kind = type_col.selectbox('Audio type', types, index=types.index(state['audio_type']), key=f'{pid}_brief_audio_type')
        # Always visible: changing a selectbox inside a form does not rerun it.
        custom_mood = st.text_input('Custom mood (used only when Mood is Custom)', value=state.get('custom_mood', ''),
                                    placeholder='e.g. bittersweet, eerie, hopeful', key=f'{pid}_brief_custom_mood')
        intensity = st.selectbox('Intensity', [0, 1, 2], index=state.get('intensity', 1),
                                 format_func=lambda value: INTENSITY_LEVELS[value], key=f'{pid}_brief_intensity')
        duration = st.slider('Audio length (seconds)', 5, 20, int(state['duration']), key=f'{pid}_brief_duration')
        notes = st.text_input('Additional focus or clarification (optional)', value=state.get('enhancement_notes', ''),
                              placeholder='e.g. steady rain, no sudden thunder', key=f'{pid}_brief_notes')
        st.caption('Buttons apply your settings. Dragging the slider does not reload the page or generate audio.')
        create = st.form_submit_button('Create prompt', type='primary')
        find = st.form_submit_button('Find sound ideas (optional)')
        suggest = st.form_submit_button('Suggest mood from scene')
    if create or find or suggest:
        previous = tuple(state.get(field) for field in (
            'scene', 'mood', 'audio_type', 'duration', 'custom_mood', 'intensity', 'enhancement_notes'))
        for field, value in [('scene', scene), ('mood', mood), ('audio_type', kind), ('duration', duration),
                             ('custom_mood', custom_mood), ('intensity', intensity), ('enhancement_notes', notes)]:
            change_field(st.session_state, pid, field, value)
        # A manually rebuilt brief starts a new request rather than a revision.
        current = (scene, mood, kind, duration, custom_mood, intensity, notes)
        if create or previous != current:
            for key in ('active_parent_version_id', 'active_feedback_text', 'active_feedback_struct', 'retained_preferences'):
                st.session_state.pop(key, None)
    if suggest:
        try:
            st.session_state[f'{pid}_mood_suggestion'] = suggest_mood_from_scene(scene)
        except ValueError as error:
            st.error(str(error))
    if hint := st.session_state.get(f'{pid}_mood_suggestion'):
        st.caption(f"Suggested mood: **{hint['preset']}** · {hint['direction']}")
    if state['scene'].strip():
        direction = analyze_scene_direction(state['scene'], state['audio_type'])
        with st.expander('Prompt enhancement & clarification'):
            for note in direction['clarifications']:
                st.caption(f'• {note}')
            if direction['exclusions']:
                st.caption(f"Detected exclusions: {', '.join(direction['exclusions'])}")
    if find:
        try:
            records = load_sound_descriptions(root / 'data/sound_descriptions.csv')
            st.session_state['matches'] = retrieve_examples(state['scene'], records, state['audio_type'])
            if not st.session_state['matches']:
                st.info('No matching references. You can create a prompt directly.')
        except (OSError, ValueError) as error:
            st.error(f'Could not find sound references: {error}')
    if create:
        lookup = {r['id']: r for r in st.session_state.get('matches', [])}
        try:
            resolve_mood_text(state['mood'], state['custom_mood'])
            draft = build_prompt(
                state['scene'], state['mood'], state['audio_type'], state['duration'],
                [lookup[i] for i in state['chosen_ids'] if i in lookup],
                custom_mood=state['custom_mood'], intensity=state['intensity'],
                enhancement_notes=state['enhancement_notes'],
            )
            set_prompt(st.session_state, pid, draft)
            st.session_state[f'{pid}_scroll_to_prompt'] = True
        except ValueError as error:
            st.error(str(error))
    matches = st.session_state.get('matches', [])
    if matches:
        with st.expander('Optional sound references', expanded=bool(find)):
            lookup = {r['id']: r for r in matches}
            st.caption('References use vocabulary similarity, not confidence. Select only ideas that fit.')
            key = f'{pid}_brief_references'
            st.session_state[key] = [i for i in state['chosen_ids'] if i in lookup]
            def changed():
                state['chosen_ids'] = list(st.session_state[key])
            st.multiselect('References to include next time you create a prompt', list(lookup),
                           format_func=lambda i: lookup[i]['description'], key=key, on_change=changed)
    st.html('<h2 id="review-prompt">Review and edit your prompt</h2>')
    if state['prompt'] is None:
        st.info('Choose Create prompt to prepare your soundtrack request.')
    else:
        key = f'{pid}_studio_prompt_editor'
        st.session_state[key] = state['prompt']
        def edited():
            set_prompt(st.session_state, pid, st.session_state[key])
        st.text_area('Audio prompt', key=key, height=210, on_change=edited)
        validation = validate_prompt(state['prompt'], state['duration'])
        for message in validation['errors']:
            st.error(message)
        for message in validation.get('warnings', []):
            st.warning(message)
        st.caption('Your edits are kept when you move to Generate audio. Creating another prompt replaces them.')
    if st.session_state.pop(f'{pid}_scroll_to_prompt', False):
        st.html('''<script>(()=>{const jump=()=>{const el=document.getElementById('review-prompt');
          if(el)el.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});};
          requestAnimationFrame(()=>setTimeout(jump,150));})();</script>''', unsafe_allow_javascript=True)
    st.page_link(pages['generate'], label='Generate audio →')
