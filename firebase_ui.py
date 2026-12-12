"""Account and project sidebar for the SceneSound Streamlit app.

Project records persist here; explicit media saving is handled by media_ui.
"""

import streamlit as st

import browser_session
from browser_session import bridge_state, queue_clear, queue_save, ready

import firebase_backend
from firebase_backend import (
    BackendError,
    create_project,
    get_profile,
    get_project,
    list_projects,
    require_user,
    sign_in,
    sign_up,
    sign_out,
)


def _email_not_verified_error():
    return getattr(firebase_backend, "EmailNotVerifiedError", BackendError)


def _clear_unverified_session(message, *, email="", id_token=None):
    remembered = bridge_state(st.session_state)
    st.session_state.clear()
    st.session_state.update(remembered)
    queue_clear(st.session_state)
    if email or id_token:
        st.session_state["_pending_verification"] = {
            "email": email,
            "id_token": id_token,
            "sent": False,
        }
    st.session_state["account_login_error"] = message
    st.rerun()


def _verification_panel():
    pending = st.session_state.get("_pending_verification")
    if not isinstance(pending, dict):
        return
    email = pending.get("email") or "your email address"
    id_token = pending.get("id_token")
    with st.container(border=True, key="account_verification_panel"):
        st.markdown("**Verify your email address**")
        if pending.get("sent"):
            st.write(
                f"We sent a verification link to **{email}**. Open that link in your inbox "
                "(check spam or junk too), then sign in below."
            )
        else:
            st.write(
                f"**{email}** is not verified yet. Open the verification link in your inbox, "
                "or request a new email below."
            )
        if pending.get("error"):
            st.warning(pending["error"])
        resend_col, check_col, clear_col = st.columns(3)
        with resend_col:
            if st.button("Resend verification email", key="account_resend_verification"):
                if not id_token:
                    st.session_state["account_login_error"] = (
                        "Sign in with your email and password below to request a new verification link."
                    )
                    st.rerun()
                try:
                    send_fn = getattr(firebase_backend, "send_verification_email", None)
                    if send_fn is None:
                        raise BackendError("Verification email sending is unavailable.")
                    send_fn(id_token)
                except BackendError as error:
                    st.session_state["account_login_error"] = str(error)
                else:
                    pending["sent"] = True
                    pending.pop("error", None)
                    st.session_state["account_notice"] = (
                        f"Verification email sent to {email}. Check your inbox and spam folder."
                    )
                st.rerun()
        with check_col:
            if st.button("I've verified my email", key="account_check_verification"):
                if not id_token:
                    st.session_state["account_notice"] = "Sign in below to continue with your verified account."
                    st.session_state["_pending_account_mode"] = "Sign in"
                    st.rerun()
                try:
                    check_fn = getattr(firebase_backend, "is_email_verified", None)
                    verified = bool(check_fn and check_fn(id_token))
                except BackendError as error:
                    st.session_state["account_login_error"] = str(error)
                else:
                    if verified:
                        st.session_state.pop("_pending_verification", None)
                        st.session_state["_pending_account_mode"] = "Sign in"
                        st.session_state["account_notice"] = (
                            f"{email} is verified! Sign in with your password below to open your projects."
                        )
                    else:
                        st.session_state["account_login_error"] = (
                            "Your email is still unverified. Click the link in your email first, then check again."
                        )
                st.rerun()
        with clear_col:
            if st.button("Use another email", key="account_clear_verification"):
                st.session_state.pop("_pending_verification", None)
                st.rerun()


def _sync_query_project(project_id):
    setter = getattr(browser_session, "set_query_project", None)
    if callable(setter):
        setter(project_id)


def _cookie_auth_mode():
    checker = getattr(browser_session, "httponly_cookie_required", None)
    if callable(checker) and checker():
        return True
    return bool(st.session_state.get("_auth_bridge_cookie_mode"))


def _trigger_http_logout():
    components = getattr(getattr(st, "components", None), "v1", None)
    if components is None:
        import streamlit.components.v1 as components

    st.info("Signing you out…")
    components.html(
        """
        <script>
        fetch('/auth/logout', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Accept': 'application/json' }
        }).finally(() => {
          window.top.location.href = '/';
        });
        </script>
        """,
        height=0,
    )
    st.stop()


def _log_out():
    """Always clear local private data, even if remote invalidation fails."""
    cookie_mode = _cookie_auth_mode()
    message = "You have signed out. Unsaved work in this session was cleared."
    project_id = st.session_state.get('active_project_id')
    if project_id and st.session_state.get('_workspace_loaded') == project_id:
        try:
            from project_state import sync
            sync(st.session_state, project_id)
        except Exception:
            message = 'Signed out. Some draft changes could not be saved; previously saved project files remain available.'
    try:
        sign_out(st.session_state.get("firebase_session"))
    except Exception:
        message = (
            "Signed out on this browser and cleared unsaved work. Firebase could "
            "not confirm server-session invalidation; that session may remain "
            "valid until it expires."
        )
    finally:
        remembered = bridge_state(st.session_state)
        st.session_state.clear()
        st.session_state.update(remembered)
        queue_clear(st.session_state)
        _sync_query_project(None)
        st.session_state["account_notice"] = message
    if cookie_mode:
        _trigger_http_logout()
    st.rerun()


def _activate_project(project_id, *, target=None):
    """Start a clean workspace without carrying another project's media."""
    session = st.session_state["firebase_session"]
    # Recheck ownership on the server before changing the active project.
    project = get_project(session, project_id)
    previous_id = st.session_state.get('active_project_id')
    if previous_id and st.session_state.get('_workspace_loaded') == previous_id:
        from project_state import sync
        sync(st.session_state, previous_id)
    user_id = st.session_state["firebase_user_id"]
    remembered = bridge_state(st.session_state)
    st.session_state.clear()
    st.session_state.update(remembered)
    st.session_state.update({
        "firebase_session": session,
        "firebase_user_id": user_id,
        "active_project_id": project["id"],
    })
    queue_save(st.session_state, session, project["id"])
    if target is not None:
        st.switch_page(target)
    st.rerun()


def _login_form(slot):
    if _cookie_auth_mode():
        with slot.container():
            st.subheader("Sign in to SceneSound")
            st.caption("Sign in or create an account over HTTPS to receive a secure session cookie.")
            notice = st.session_state.pop("account_notice", None)
            if notice:
                st.info(notice)
            error = st.session_state.pop("account_login_error", None)
            if error:
                st.error(error)
            st.html(
                """
                <div style="display:flex;gap:0.75rem;flex-wrap:wrap;margin:0.5rem 0 0.75rem;">
                  <a href="/auth/login" target="_top" style="display:inline-block;padding:0.55rem 1rem;border-radius:8px;background:#2563eb;color:#fff;text-decoration:none;font-weight:600;">Sign in</a>
                  <a href="/auth/login?mode=signup" target="_top" style="display:inline-block;padding:0.55rem 1rem;border-radius:8px;border:1px solid rgba(148,163,184,0.45);color:inherit;text-decoration:none;font-weight:600;">Create account</a>
                  <a href="/auth/login?mode=reset" target="_top" style="display:inline-block;padding:0.55rem 0.75rem;color:inherit;text-decoration:underline;font-weight:500;">Forgot password?</a>
                </div>
                """
            )
        return
    # A single replaceable slot prevents the previous form lingering beside the
    # next screen while Firebase is working. Keep message positions stable too.
    if pending_mode := st.session_state.pop("_pending_account_mode", None):
        st.session_state["account_mode"] = pending_mode
    with slot.container():
        mode = st.radio(
            "Account access", ["Sign in", "Create account"],
            horizontal=True, key="account_mode",
        )
        creating = mode == "Create account"
        st.subheader("Create your SceneSound account" if creating else "Sign in to SceneSound")
        st.caption(
            "Save your scenes and soundtracks in your own projects."
            if creating else "Open your projects and start shaping the sound of your scene."
        )
        notice_slot = st.empty()
        notice = st.session_state.pop("account_notice", None)
        if notice:
            notice_slot.info(notice)
        error_slot = st.empty()
        error = st.session_state.pop("account_login_error", None)
        if error:
            error_slot.error(error)
        _verification_panel()
        with st.form("account_login", clear_on_submit=True):
            name = st.text_input('Display name (optional)', max_chars=80) if mode == 'Create account' else ''
            email = st.text_input("Email", key="account_email")
            password = st.text_input("Password", type="password", key="account_password")
            confirm = st.text_input('Confirm password', type='password') if mode == 'Create account' else None
            submitted = st.form_submit_button(mode, type="primary")
        st.caption(
            "Use at least 8 characters for your password. Email verification is required before signing in. "
            "Already have an account? Choose Sign in."
            if creating else "Welcome back! Sign in to open your projects. "
            "New to SceneSound? Choose Create account."
        )
        reset_fn = getattr(firebase_backend, "send_password_reset_email", None)
        reset_email = ""
        reset_submitted = False
        if not creating and callable(reset_fn):
            with st.expander("Forgot password?"):
                with st.form("account_password_reset", clear_on_submit=True):
                    reset_email = st.text_input("Account email", key="account_reset_email")
                    reset_submitted = st.form_submit_button("Send reset link")
    if not creating and callable(reset_fn) and reset_submitted:
        try:
            st.session_state["account_notice"] = reset_fn(reset_email)
        except BackendError as error:
            st.session_state["account_login_error"] = str(error)
        st.rerun()
    if submitted:
        slot.empty()
        try:
            with slot.container():
                with st.spinner("Creating your account…" if creating else "Signing in…"):
                    if mode == 'Create account' and password != confirm:
                        raise BackendError('The passwords do not match.')
                    session = sign_up(email, password, name) if mode == 'Create account' else sign_in(email, password)
        except BackendError as error:
            unverified_cls = _email_not_verified_error()
            if unverified_cls is not BackendError and isinstance(error, unverified_cls):
                remembered = bridge_state(st.session_state)
                st.session_state.clear()
                st.session_state.update(remembered)
                queue_clear(st.session_state)
                st.session_state["_pending_verification"] = {
                    "email": getattr(error, "email", email.strip()),
                    "id_token": getattr(error, "id_token", None),
                    "sent": False,
                }
            st.session_state["account_login_error"] = str(error)
        except Exception:
            st.session_state["account_login_error"] = (
                "Account access could not be completed. If you were creating an account, "
                "try signing in before registering again; your account may already exist."
            )
        else:
            # A new sign-in must never inherit another account's media or widgets.
            remembered = bridge_state(st.session_state)
            st.session_state.clear()
            st.session_state.update(remembered)
            if isinstance(session, dict) and session.get("verification_required"):
                queue_clear(st.session_state)
                verified_email = session.get("email") or email.strip()
                st.session_state["_pending_verification"] = {
                    "email": verified_email,
                    "id_token": session.get("id_token"),
                    "sent": bool(session.get("verification_sent", True)),
                    "error": session.get("verification_error"),
                }
                st.session_state["account_mode"] = "Sign in"
                st.session_state["account_notice"] = (
                    f"Account created for {verified_email}. "
                    "Verify your email from the link in your inbox, then sign in."
                )
            else:
                st.session_state["firebase_session"] = session
                queue_save(st.session_state, session)
        slot.empty()
        st.rerun()



def _verified_account():
    """Verify restored browser credentials before showing private account data."""
    session = st.session_state.get('firebase_session')
    if not session:
        return None
    try:
        claims = require_user(session)
    except Exception as error:
        unverified_cls = _email_not_verified_error()
        if unverified_cls is not BackendError and isinstance(error, unverified_cls):
            _clear_unverified_session(
                str(error),
                email=getattr(error, "email", ""),
                id_token=getattr(error, "id_token", None),
            )
            return None
        st.warning('Your sign-in could not be verified. Retry the connection or sign in again.')
        if st.button('Retry connection', key='account_retry_identity'):
            st.rerun()
        if st.button('Sign in again', key='account_reset_identity'):
            _log_out()
        return None
    previous = st.session_state.get('firebase_user_id')
    if previous != claims['uid']:
        remembered = bridge_state(st.session_state)
        # A restored project ID is only a candidate; get_project will recheck
        # ownership. Never retain a different already-verified user's workspace.
        candidate = st.session_state.get('active_project_id') if previous is None else None
        st.session_state.clear()
        st.session_state.update(remembered)
        st.session_state.update(firebase_session=session, firebase_user_id=claims['uid'])
        if candidate:
            st.session_state['active_project_id'] = candidate
    return claims


def _home_projects(session, projects, pages):
    st.subheader('Open or create a project')
    st.caption('Open an existing scene or start a new project to create its soundtrack.')
    projects = sorted(projects, key=lambda row: (row.get('title', '').casefold(), row['id']))
    lookup = {row['id']: row for row in projects}
    active_id = st.session_state.get('active_project_id')
    opened, created = st.columns(2)
    with opened:
        st.markdown('**Open a project**')
        if projects:
            ids = list(lookup)
            if len(ids) == 1:
                selected = ids[0]
                st.write(lookup[selected].get('title', 'Untitled'))
            else:
                selected = st.selectbox(
                    'Your projects', ids, index=ids.index(active_id) if active_id in ids else 0,
                    format_func=lambda value: lookup[value].get('title', 'Untitled'),
                    key='home_project_choice',
                )
            if st.button('Open project →', type='primary', key='home_open_project'):
                try:
                    if selected == active_id:
                        get_project(session, selected)
                        st.switch_page(pages['scene'])
                    else:
                        _activate_project(selected, target=pages['scene'])
                except BackendError as error:
                    st.error(str(error))
                except Exception:
                    st.error('This project could not be opened. Retry the same project.')
        else:
            st.info('Your first project starts here. Give it a name in Create a project.')
    with created:
        st.markdown('**Create a project**')
        with st.form('home_create_project', clear_on_submit=True):
            title = st.text_input('Project name', max_chars=120, placeholder='e.g. Night street scene')
            create = st.form_submit_button('Create project →', type='primary')
        if create:
            try:
                project_id = create_project(session, title)
                _activate_project(project_id, target=pages['scene'])
            except BackendError as error:
                st.error(str(error))
            except Exception:
                st.error('The project could not be opened. Check Your projects before creating it again.')


def show_home_workspace(pages):
    """Account form or project picker directly on Home, never in a sidebar."""
    if not ready(st.session_state):
        st.info('Preparing your workspace…')
        if st.button('Use sign-in form', key='home_manual_signin'):
            st.session_state['_auth_bridge_bypass'] = True
            st.session_state['_auth_bridge_ready'] = True
            st.rerun()
        return
    if notice := st.session_state.get('_auth_bridge_notice'):
        st.info(notice)
    with st.container(border=True, key='home_account_panel'):
        if not st.session_state.get('firebase_session'):
            st.markdown('**Start here: sign in or create an account to save your work.**')
            _login_form(st.empty())
            return
        claims = _verified_account()
        if claims is None:
            return
        session = st.session_state['firebase_session']
        try:
            profile = get_profile(session)
            projects = list_projects(session)
        except Exception:
            st.error('Your projects could not be loaded. Retry the connection.')
            if st.button('Retry project list', key='home_retry_projects'):
                st.rerun()
            return
        st.caption(f"Signed in as {profile.get('display_name') or claims.get('email') or 'SceneSound user'}")
        _home_projects(session, projects, pages)
        if profile.get('role') == 'admin' and st.button('Generation dashboard', key='home_admin_dashboard'):
            st.session_state['show_generation_admin'] = True
            st.switch_page(pages['scene'])


def require_workspace(home_page=None):
    """Authorize a private page; Home owns sign-in and project selection."""
    if not st.session_state.get('firebase_session'):
        if home_page is not None:
            st.switch_page(home_page)
        st.info('Sign in on Home to open or create a project.')
        st.stop()
    claims = _verified_account()
    if claims is None:
        st.stop()
    session = st.session_state['firebase_session']
    try:
        profile = get_profile(session)
    except Exception:
        st.error('Your account could not be loaded. Retry the connection.')
        st.stop()
    with st.sidebar:
        st.header('Your Sound Studio')
        st.text(profile.get('display_name') or claims.get('email', 'Signed in'))
        if st.button('Open / create project', key='account_projects_home') and home_page is not None:
            st.switch_page(home_page)
        if st.button('Log out', key='account_logout'):
            _log_out()
        with st.expander('Profile'):
            st.caption(f"Role: {profile.get('role', 'client')}")
            st.caption(f"Name: {profile.get('display_name') or 'Not set'}")
            update_name_fn = getattr(firebase_backend, "update_display_name", None)
            if callable(update_name_fn):
                with st.form('profile_display_name_form'):
                    new_name = st.text_input(
                        'Display name',
                        value=profile.get('display_name') or '',
                        max_chars=80,
                        key='profile_display_name_input',
                    )
                    if st.form_submit_button('Save name'):
                        try:
                            update_name_fn(session, new_name)
                        except BackendError as error:
                            st.error(str(error))
                        else:
                            st.success('Display name updated.')
                            st.rerun()
        if profile.get('role') == 'admin':
            st.checkbox('Show generation dashboard', key='show_generation_admin')
        else:
            st.session_state.pop('show_generation_admin', None)
    if profile.get('role') == 'admin' and st.session_state.get('show_generation_admin'):
        from admin_generation_ui import show_generation_dashboard
        show_generation_dashboard(session)
        st.stop()
    active_id = st.session_state.get('active_project_id')
    if not active_id:
        reader = getattr(browser_session, 'query_project', None)
        if callable(reader):
            if restored_id := reader():
                st.session_state['active_project_id'] = restored_id
                active_id = restored_id
    if not active_id:
        if home_page is not None:
            st.switch_page(home_page)
        st.info('Open Home to choose or create a project.')
        st.stop()
    try:
        project = get_project(session, active_id)
        _sync_query_project(project['id'])
        return project
    except BackendError as error:
        st.session_state.pop('active_project_id', None)
        _sync_query_project(None)
        st.error(str(error))
    except Exception:
        st.error('This project could not be verified. Retry, or choose a project on Home.')
    if home_page is not None:
        st.page_link(home_page, label='Open or create a project on Home')
    st.stop()
