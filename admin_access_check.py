"""Optional local permission test: python -m streamlit run admin_access_check.py --server.port 8502

Uses the existing account/project sidebar. No AI API or admin dashboard operation.
"""
import streamlit as st

from firebase_backend import BackendError, require_admin
from firebase_ui import require_workspace


st.set_page_config(page_title="SceneSound · Admin permission check", page_icon="🔒")
st.title("SceneSound admin permission check")
st.caption("Sign in and open one of your projects using the existing account sidebar.")
project = require_workspace()
st.write(f"Current project: {project['title']}")
st.caption("This checks the current server-side role. It does not generate audio or change account roles.")

if st.button("Test admin access", type="primary"):
    try:
        require_admin(st.session_state["firebase_session"])
    except BackendError as error:
        st.error(str(error))
    except Exception:
        st.error("Access could not be verified. Check the Firebase connection and try again.")
    else:
        st.success("Admin access allowed. Your current role passed the backend check.")
