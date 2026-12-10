"""Public home page: no sign-in, project query or paid-model call."""
import streamlit as st
from ui.components import hero, features


def render(project, root, pages):
    hero(paged=True)
    st.markdown('Turn a scene description into a soundtrack, then combine it with your footage.')
    st.page_link(pages['scene'], label='Create a soundtrack →')
    st.caption('Sign in when you enter the studio. You can explore this page without an account.')
    features()
    st.subheader('Hear it in context')
    st.caption('A prerecorded example: the same nighttime scene with a soundtrack. Press play and check that the player is unmuted.')
    example = root / 'static/home-demo.mp4'
    if example.exists():
        st.video(str(example))
    else:
        st.info('The combined example is unavailable. You can use the example footage on Preview & export.')
    st.markdown('**1 · Describe** your scene and create an editable prompt.  \n'
                '**2 · Generate** audio and download the soundtrack.  \n'
                '**3 · Preview** your audio with an uploaded or example video.')
