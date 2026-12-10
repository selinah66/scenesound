"""Compare completed versions using shared footage and the existing player."""
import streamlit as st

from comparison_ui import show_comparison
from studio_state import inputs


def render(project, root, pages):
    state = inputs(st.session_state, project["id"])
    show_comparison(project, state["video"])
