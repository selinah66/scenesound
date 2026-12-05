"""Annie + Lana's editor, using the MVP's server-side audio provider."""
import os
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

from mvp.audio import StableAudioError
from .backend import EditorBackend, check_stability_key

def configured_key():
    key = os.getenv("STABILITY_API_KEY", "")
    if not key:
        try:
            key = st.secrets.get("STABILITY_API_KEY", "")
        except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
            pass
    key = key if isinstance(key, str) else ""
    return key.strip() or st.session_state.get("editor_stability_key", "").strip()


def render():
    st.set_page_config(page_title="SceneSound · Annie + Lana", page_icon="🎬",
                       layout="wide", initial_sidebar_state="collapsed")
    st.markdown("""<style>
    [data-testid="stMainBlockContainer"]{padding-top:1rem;padding-bottom:0;max-width:none}
    [data-testid="stMainBlockContainer"]>div{gap:0.4rem}
    </style>""", unsafe_allow_html=True)
    key = configured_key()
    with st.expander("Generation setup · " + ("Stability key entered" if key else "add a Stability API key"), expanded=not bool(key)):
        st.caption("The key stays on the Python server and is never passed to the editor. "
                   "For deployment, set STABILITY_API_KEY in Streamlit Secrets. "
                   "A session key entered below lasts only for this browser session.")
        st.text_input("Stability API key", type="password", key="editor_stability_key",
                      placeholder="Optional when configured in server secrets")
        if st.button("Check API key", disabled=not bool(key)):
            try:
                with st.spinner("Checking the key with Stability AI…"):
                    check_stability_key(key)
                st.success("Stability accepted this key. Audio generation still requires credits.")
            except StableAudioError as error:
                st.error(str(error))
        st.caption("Checking the key uses no generation credits. With Stable Audio selected, "
                   "Suggest audio layers starts one preview for your requested layer and uses credits.")
    backend = st.session_state.setdefault("scenesound_editor_backend", EditorBackend())
    response = st.session_state.get("scenesound_editor_response")
    editor = declare_component("scenesound_editor", path=str(Path(__file__).parent / "frontend"))
    event = editor(config={"configured": bool(key), "connected": True},
                    response=response, key="annie_lana_editor", default=None)
    if event and isinstance(event, dict) and event.get("id") not in backend.responses:
        result = backend.handle(event, key)
        if result:
            st.session_state.scenesound_editor_response = result
            st.rerun()
