"""Run from the repo root: python -m streamlit run firebase_backend_demo.py"""
import streamlit as st

from firebase_backend import (
    BackendError,
    sign_in,
    sign_out,
    require_user,
    get_profile,
    update_display_name,
    is_admin,
    create_project,
    list_projects,
    get_project,
)

st.set_page_config(page_title="SceneSound · Account test", page_icon="🎬")
st.title("SceneSound: accounts and saved projects")
st.caption("Backend integration test. This page does not generate audio or upload media.")


def forget_local_user():
    # Remove all private page state when changing identities.
    for key in list(st.session_state):
        st.session_state.pop(key, None)


session = st.session_state.get("firebase_session")
if session:
    try:
        require_user(session)
    except BackendError as error:
        forget_local_user()
        st.warning(str(error))
        session = None
    except Exception:
        st.error("Could not verify the server session. Check the Firestore connection and retry.")
        st.stop()

if not session:
    st.info("Use an Email/Password account created in Firebase Authentication.")
    with st.form("firebase_login", clear_on_submit=True):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submit = st.form_submit_button("Sign in")
    if submit:
        try:
            result = sign_in(email, password)
        except BackendError as error:
            st.error(str(error))
        except Exception:
            st.error("Sign-in setup failed. Check Firebase Authentication and Firestore configuration.")
        else:
            forget_local_user()
            st.session_state["firebase_session"] = result
            st.rerun()
    st.stop()

if st.sidebar.button("Log out"):
    try:
        sign_out(session)
    except Exception:
        st.error("Server sign-out could not be confirmed. Retry when Firestore is reachable.")
        st.stop()
    forget_local_user()
    st.rerun()

try:
    profile = get_profile(session)
    st.sidebar.write("Signed in as", profile.get("email", ""))
    st.sidebar.caption("Role: " + profile.get("role", "client"))
    with st.form("profile", clear_on_submit=False):
        name = st.text_input("Display name", value=profile.get("display_name", ""), max_chars=80)
        save_name = st.form_submit_button("Save display name")
    if save_name:
        update_display_name(session, name)
        st.success("Display name saved.")

    st.subheader("Create a project")
    with st.form("create_project", clear_on_submit=True):
        title = st.text_input("Project title", max_chars=120)
        create = st.form_submit_button("Save project")
    if create:
        project_id = create_project(session, title)
        st.success("Project saved. ID: " + project_id)

    st.subheader("My saved projects")
    projects = list_projects(session)
    if not projects:
        st.info("No projects yet. Save one above.")
    for project in projects:
        st.write(project["title"])
        st.caption("Project ID: " + project["id"])

    st.subheader("Ownership test")
    st.caption("Enter a project ID. Another user's project must be refused.")
    with st.form("open_project"):
        requested_id = st.text_input("Project ID")
        open_project = st.form_submit_button("Open project")
    if open_project:
        project = get_project(session, requested_id.strip())
        st.success("Access allowed: " + project["title"])
except BackendError as error:
    st.error(str(error))
except Exception:
    st.error("The database operation failed. Check Firebase service availability and project configuration.")
