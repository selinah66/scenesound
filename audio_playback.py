"""Accessible audio playback using a local WAV preview; downloads keep originals."""
import streamlit as st
from media_audio import AudioError, cached_audio


def play_audio(record):
    try:
        prepared = cached_audio(st.session_state, record['data'])
    except AudioError as error:
        st.error(str(error))
        return False
    st.audio(prepared, format='audio/wav')
    return True
