"""The editor itself is mounted in app.py so its timeline survives navigation."""
import streamlit as st


def render(project, root, pages):
    st.header("Edit soundtrack")
    st.caption("Trim clips, adjust volume and fades, layer tracks, and organize takes by mood.")
    st.info("Choose Save version to keep a mix in this session. Then use Save WAV to project for lasting storage, or Add to comparison to compare it with other versions.")
    st.caption("Open saved audio from Saved project files in the sidebar, or load sample audio on Generate & preview. Editing uses existing audio and submits no generation request.")
