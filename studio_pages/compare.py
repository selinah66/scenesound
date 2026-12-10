"""Optional comparison with audio and combined-video downloads."""
import streamlit as st
from comparison_ui import show_comparison
from studio_state import inputs


def render(project, root, pages):
    state = inputs(st.session_state, project['id'])
    if not state['video']:
        st.info('Choose a video on Preview & export to compare soundtracks against the same scene.')
        st.page_link(pages['preview'], label='Choose video')
    show_comparison(project, state['video'], allow_demo=False)
