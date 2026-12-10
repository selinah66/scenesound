"""Step one combines the brief, duration and prompt review in one page."""
from html import escape
import streamlit as st
from mvp.nlp import load_sound_descriptions, retrieve_examples
from mvp.prompts import build_prompt
from studio_state import inputs, change_field, set_prompt


def render(project, root, pages):
    pid = project['id']
    state = inputs(st.session_state, pid)
    st.header('1. Describe your scene')
    st.caption('Describe the sound you want and create a prompt. Add video later on Preview & export.')
    with st.form('scene_brief', enter_to_submit=False):
        scene = st.text_area('What happens in the scene?', value=state['scene'], height=135, key='_brief_scene')
        mood_col, type_col = st.columns(2)
        moods = ['Tense', 'Calm', 'Melancholic', 'Joyful', 'Urgent']
        types = ['Ambience', 'Sound effect', 'Instrumental music']
        mood = mood_col.selectbox('Mood', moods, index=moods.index(state['mood']), key='_brief_mood')
        kind = type_col.selectbox('Audio type', types, index=types.index(state['audio_type']), key='_brief_audio_type')
        duration = st.slider('Audio length (seconds)', 5, 20, int(state['duration']), key='_brief_duration')
        st.caption('Settings are applied when you choose a button below. Dragging the slider does not reload the page.')
        create = st.form_submit_button('Create prompt', type='primary')
        find = st.form_submit_button('Find sound ideas (optional)')
    try:
        records = load_sound_descriptions(root / 'data/sound_descriptions.csv')
    except (OSError, ValueError) as error:
        st.error(f'Could not load sound references: {error}')
        return
    if create or find:
        for field, value in [('scene', scene), ('mood', mood), ('audio_type', kind), ('duration', duration)]:
            change_field(st.session_state, pid, field, value)
        if find:
            try: st.session_state['matches'] = retrieve_examples(scene, records, kind)
            except ValueError as error: st.error(str(error))
        if create:
            lookup = {r['id']: r for r in st.session_state.get('matches', [])}
            try:
                draft = build_prompt(scene, mood, kind, duration, [lookup[i] for i in state['chosen_ids'] if i in lookup])
                set_prompt(st.session_state, pid, draft)
                st.session_state['scroll_to_prompt'] = True
            except ValueError as error: st.error(str(error))
    matches = st.session_state.get('matches', [])
    if matches:
        with st.expander('Optional sound references', expanded=bool(find)):
            lookup = {r['id']: r for r in matches}
            st.caption('Text references use vocabulary similarity. Select only ideas that fit.')
            key = '_brief_references'
            if key not in st.session_state:
                st.session_state[key] = [i for i in state['chosen_ids'] if i in lookup]
            def changed():
                state['chosen_ids'] = list(st.session_state[key])
            st.multiselect('References to include next time you create a prompt', list(lookup),
                           format_func=lambda i: lookup[i]['description'], key=key, on_change=changed)
    st.html('<h2 id="review-prompt">Review and edit your prompt</h2>')
    if state['prompt'] is None:
        st.info('Choose Create prompt to prepare your soundtrack request.')
    else:
        key = '_studio_prompt_editor'
        st.session_state[key] = state['prompt']
        def edited(): set_prompt(st.session_state, pid, st.session_state[key])
        st.text_area('Audio prompt', key=key, height=210, on_change=edited)
        st.caption('Your edits are kept when you move to Generate audio. Creating another prompt replaces them.')
    if st.session_state.pop('scroll_to_prompt', False):
        st.html('''<script>(()=>{const jump=()=>{const el=document.getElementById('review-prompt');
          if(el)el.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});};
          requestAnimationFrame(()=>setTimeout(jump,150));})();</script>''', unsafe_allow_javascript=True)
    st.page_link(pages['generate'], label='Generate audio →')
