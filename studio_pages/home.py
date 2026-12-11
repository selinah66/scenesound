"""Home with inline account access and owned-project selection."""
import streamlit as st
from firebase_ui import show_home_workspace
from ui.components import hero, features


def render(project, root, pages):
    hero(paged=True)
    st.markdown('Turn a scene description into a soundtrack, then combine it with your footage.')
    show_home_workspace(pages)
    features()
    st.subheader('Hear it in context')
    st.caption('A prerecorded example: the same nighttime scene with a soundtrack. Press play to listen.')
    example = root / 'static/home-demo.mp4'
    if example.exists():
        st.video(str(example))
    else:
        st.info('The example is unavailable. You can use example footage on Preview & export.')
