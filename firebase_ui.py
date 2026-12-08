"""Account and project sidebar for the SceneSound Streamlit app.

Project records persist here; explicit media saving is handled by media_ui.
"""

import streamlit as st

from firebase_backend import (
    BackendError,
    create_project,
    get_profile,
    get_project,
    list_projects,
    require_user,
    sign_in,
    sign_out,
    update_display_name,
)


def _log_out():
    """Always clear local private data, even if remote invalidation fails."""
    message = "You have signed out. Unsaved work in this session was cleared."
    try:
        sign_out(st.session_state.get("firebase_session"))
    except Exception:
        message = (
            "Signed out on this browser and cleared unsaved work. Firebase could "
            "not confirm server-session invalidation; that session may remain "
            "valid until it expires."
        )
    finally:
        st.session_state.clear()
        st.session_state["account_notice"] = message
    st.rerun()


def _activate_project(project_id):
    """Start a clean workspace without carrying another project's media."""
    if st.session_state.get("stable_audio_generation_id"):
        raise BackendError("Retrieve or forget the pending request before switching projects.")
    session = st.session_state["firebase_session"]
    # Recheck ownership on the server before changing the active project.
    project = get_project(session, project_id)
    user_id = st.session_state["firebase_user_id"]
    st.session_state.clear()
    st.session_state.update({
        "firebase_session": session,
        "firebase_user_id": user_id,
        "active_project_id": project["id"],
    })
    st.rerun()


def _login_form(slot):
    # A single replaceable slot prevents the previous form lingering beside the
    # next screen while Firebase is working. Keep message positions stable too.
    with slot.container():
        st.subheader("Sign in to SceneSound")
        st.caption("Open your projects and start shaping the sound of your scene.")
        notice_slot = st.empty()
        notice = st.session_state.pop("account_notice", None)
        if notice:
            notice_slot.info(notice)
        error_slot = st.empty()
        error = st.session_state.pop("account_login_error", None)
        if error:
            error_slot.error(error)
        with st.form("account_login", clear_on_submit=True):
            email = st.text_input("Email", key="account_email")
            password = st.text_input("Password", type="password", key="account_password")
            submitted = st.form_submit_button("Sign in", type="primary")
        st.caption("Use an account created in this project's Firebase Authentication console.")
    if submitted:
        slot.empty()
        try:
            with slot.container():
                with st.spinner("Signing in…"):
                    session = sign_in(email, password)
        except BackendError as error:
            st.session_state["account_login_error"] = str(error)
        except Exception:
            st.session_state["account_login_error"] = (
                "Sign-in is unavailable. Check the Firebase setup or try again later."
            )
        else:
            # A new sign-in must never inherit another account's media or widgets.
            st.session_state.clear()
            st.session_state["firebase_session"] = session
        slot.empty()
        st.rerun()


def require_workspace():
    """Stop the page unless the user and selected project are authorized.

    Call before rendering upload, generation, playback, or download controls.
    Do not cache this function or any user-specific result.
    """
    # Reserve/clear the same login location before slow identity verification.
    login_slot = st.empty()
    session = st.session_state.get("firebase_session")
    if not session:
        _login_form(login_slot)
        st.stop()

    try:
        claims = require_user(session)
    except Exception:
        st.error("Your sign-in could not be verified. Retry, or sign out and sign in again.")
        if st.button("Retry sign-in check"):
            st.rerun()
        if st.button("Sign out and clear this session"):
            _log_out()
        st.stop()

    previous_user = st.session_state.get("firebase_user_id")
    if previous_user != claims["uid"]:
        st.session_state.clear()
        st.session_state.update({
            "firebase_session": session,
            "firebase_user_id": claims["uid"],
        })
        # Fresh logins already cleared all state in _login_form. Continue this
        # run instead of making the browser perform a second login transition.
        if previous_user is not None:
            st.rerun()

    with st.sidebar:
        st.header("Your Sound Studio")
        st.text(claims.get("email", "Signed in"))
        st.caption("Signing out clears unsaved media and pending-request tracking in this session.")
        if st.button("Log out", key="account_logout"):
            _log_out()

        try:
            profile = get_profile(session)
            projects = list_projects(session)
        except Exception:
            st.error("Your account or projects could not be loaded. Try again shortly.")
            st.stop()

        with st.expander("Profile"):
            st.caption(f"Role: {profile.get('role', 'client')}")
            with st.form("account_profile"):
                name = st.text_input(
                    "Display name", value=profile.get("display_name", ""), max_chars=80,
                )
                save_name = st.form_submit_button("Save name")
            if save_name:
                try:
                    update_display_name(session, name)
                except BackendError as error:
                    st.error(str(error))
                except Exception:
                    st.error("Your display name could not be saved. Try again later.")
                else:
                    st.success("Display name saved.")

        st.divider()
        st.subheader("Projects")
        st.caption(
            "Project names are saved to your account. Use Save to project for audio "
            "and video previews. Switching projects clears other unsaved work."
        )
        pending = bool(st.session_state.get("stable_audio_generation_id"))
        if pending:
            st.info("Retrieve or forget the pending audio request before creating or switching projects.")

        projects.sort(key=lambda row: (row.get("title", "").casefold(), row["id"]))
        lookup = {project["id"]: project for project in projects}
        project_ids = list(lookup)
        active_id = st.session_state.get("active_project_id")
        if project_ids:
            selected_id = st.selectbox(
                "Choose a project", options=project_ids,
                index=project_ids.index(active_id) if active_id in project_ids else 0,
                format_func=lambda key: f"{lookup[key].get('title', 'Untitled')} · {key[:6]}",
                key="account_project_choice", disabled=pending,
            )
            if st.button(
                "Open project", key="account_open_project",
                disabled=pending or selected_id == active_id,
            ):
                try:
                    _activate_project(selected_id)
                except BackendError as error:
                    st.error(str(error))
                except Exception:
                    st.error("This project could not be opened. Try again later.")
        else:
            st.caption("Create your first project below.")

        with st.form("account_create_project", clear_on_submit=True):
            title = st.text_input("New project name", max_chars=120, disabled=pending)
            create = st.form_submit_button("Create project", disabled=pending)
        if create:
            try:
                project_id = create_project(session, title)
                _activate_project(project_id)
            except BackendError as error:
                st.error(str(error))
            except Exception:
                st.error("The project could not be created or opened. Check your project list before retrying.")

    active_id = st.session_state.get("active_project_id")
    if not active_id:
        st.info("Create or open a project in the sidebar to begin. On a phone, open the sidebar using the top-left arrow.")
        st.stop()
    try:
        # Never trust a title or owner ID supplied by a widget.
        return get_project(session, active_id)
    except BackendError as error:
        st.error(str(error))
        st.stop()
    except Exception:
        st.error("This project could not be verified. Try again later.")
        st.stop()
