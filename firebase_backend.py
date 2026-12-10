"""Server-side Firebase login, profiles, and owner-only project access.

Keep service credentials on the Streamlit server. Do not expose this module's
privileged database client to user-selected arbitrary database operations.
"""
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
import secrets

import firebase_admin
from firebase_admin import auth, credentials, firestore
from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore_v1.base_query import FieldFilter

import requests

class BackendError(RuntimeError):
    """A safe message for the demonstration interface."""


@lru_cache(maxsize=1)
def _clients():
    # Only a privileged, stateless SDK client is shared. Never cache user login.
    import streamlit as st

    try:
        app = firebase_admin.get_app("scenesound")
    except ValueError:
        try:
            info = json.loads(st.secrets["firebase"]["service_account_json"])
            credential = credentials.Certificate(info)
        except Exception:
            raise BackendError("Check the Firebase service-account JSON in Streamlit Secrets.") from None
        app = firebase_admin.initialize_app(credential, name="scenesound")
    return app, firestore.client(app=app)


def _session_ref(db, session_token):
    return db.collection("scenesound_sessions").document(
        sha256(session_token.encode("utf-8")).hexdigest()
    )


def sign_in(email, password):
    """Verify credentials with Firebase, then create a revocable app session."""
    import streamlit as st

    if not isinstance(email, str) or not email.strip() or not password:
        raise BackendError("Enter your email and password.")
    try:
        api_key = st.secrets["firebase"]["web_api_key"]
    except Exception:
        raise BackendError("Add web_api_key inside your existing [firebase] Secrets section.") from None
    app, db = _clients()
    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
            params={"key": api_key},
            json={"email": email.strip(), "password": password, "returnSecureToken": True},
            timeout=(5, 20),
        )
    except requests.RequestException:
        raise BackendError("Could not reach Firebase Authentication. Try again later.") from None
    if response.status_code != 200:
        raise BackendError("Sign-in failed. Check your credentials and Email/Password configuration.")
    try:
        id_token = response.json()["idToken"]
        claims = auth.verify_id_token(id_token, app=app, check_revoked=True)
    except Exception:
        raise BackendError("Firebase could not verify this sign-in. Check the project configuration.") from None
    return _create_session(claims, db, id_token=id_token)


def _create_session(claims, db, display_name="", *, id_token):
    uid = claims["uid"]
    profile_ref = db.collection("profiles").document(uid)
    try:
        profile_ref.create({
            "display_name": display_name, "role": "client", "created_at": firestore.SERVER_TIMESTAMP,
        })
    except AlreadyExists:
        pass  # Signing in again must not replace an existing role or profile.
    session_token = secrets.token_urlsafe(32)
    _session_ref(db, session_token).set({
        "uid": uid,
        "expires_at": datetime.fromtimestamp(claims["exp"], tz=timezone.utc),
        "created_at": firestore.SERVER_TIMESTAMP,
    })
    # No password or refresh token is stored. Reauthentication is required on expiry.
    return {"id_token": id_token, "session_token": session_token}


def sign_up(email, password, display_name=""):
    """Register through Firebase's public password policy; new roles are client-only."""
    if not isinstance(email, str) or "@" not in email or len(email.strip()) > 254:
        raise BackendError("Enter a valid email address.")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise BackendError("Use a password of 8–128 characters.")
    if not isinstance(display_name, str) or len(display_name.strip()) > 80:
        raise BackendError("Keep your display name under 81 characters.")
    import streamlit as st
    try:
        api_key = st.secrets["firebase"]["web_api_key"]
    except Exception:
        raise BackendError("Account creation is unavailable. Ask the team to check Firebase configuration.") from None
    app, db = _clients()
    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:signUp", params={"key": api_key},
            json={"email": email.strip(), "password": password, "returnSecureToken": True}, timeout=(5, 20),
        )
    except requests.RequestException:
        raise BackendError("Account creation could not be confirmed. Try signing in before creating it again.") from None
    if response.status_code != 200:
        raise BackendError("Account creation was not completed. Try signing in if you already registered, or check the project's password policy.")
    try:
        claims = auth.verify_id_token(response.json()["idToken"], app=app, check_revoked=True)
    except Exception:
        raise BackendError("Your account may exist, but sign-in could not be confirmed. Try signing in.") from None
    session = _create_session(claims, db, display_name.strip(), id_token=response.json()["idToken"])
    session["id_token"] = response.json()["idToken"]
    return session


def require_user(session):
    """Verify identity and the server session before each protected operation."""
    if not isinstance(session, dict):
        raise BackendError("Please sign in.")
    token, session_token = session.get("id_token"), session.get("session_token")
    if not isinstance(token, str) or not isinstance(session_token, str) or not token or not session_token:
        raise BackendError("Please sign in.")
    app, db = _clients()
    try:
        claims = auth.verify_id_token(token, app=app, check_revoked=True)
    except Exception:
        raise BackendError("Your session could not be verified. Sign in again or retry later.") from None
    saved = _session_ref(db, session_token).get()
    data = saved.to_dict() if saved.exists else None
    if (not data or data.get("uid") != claims.get("uid")
            or not isinstance(data.get("expires_at"), datetime)
            or data["expires_at"] <= datetime.now(timezone.utc)):
        raise BackendError("Your session has ended. Please sign in again.")
    return claims


def sign_out(session):
    """Invalidate this app session on the server; other devices are unaffected."""
    if isinstance(session, dict) and isinstance(session.get("session_token"), str):
        _, db = _clients()
        _session_ref(db, session["session_token"]).delete()


def get_profile(session):
    claims = require_user(session)
    _, db = _clients()
    snapshot = db.collection("profiles").document(claims["uid"]).get()
    return {"email": claims.get("email", ""), **(snapshot.to_dict() or {})}


def update_display_name(session, display_name):
    claims = require_user(session)
    if not isinstance(display_name, str) or not 1 <= len(display_name.strip()) <= 80:
        raise BackendError("Use a display name of 1–80 characters.")
    _, db = _clients()
    # Whitelist one editable field. Never accept a role from the interface.
    db.collection("profiles").document(claims["uid"]).update(
        {"display_name": display_name.strip()}
    )


def is_admin(session):
    """Use for UI visibility; privileged backend actions must call require_admin."""
    return get_profile(session).get("role") == "admin"


def require_admin(session):
    """Return verified identity only if its current Firestore role is admin.

    Call at the start of every privileged backend operation, before reading or
    changing admin-only data. Roles supplied by widgets/session dictionaries or
    stale cached UI state are not trusted. Ordinary project owner checks still
    apply; this function does not automatically grant access to private media.
    """
    claims = require_user(session)
    _, db = _clients()
    try:
        snapshot = db.collection("profiles").document(claims["uid"]).get()
        profile = snapshot.to_dict() if snapshot.exists else None
    except Exception:
        raise BackendError("Admin permissions could not be verified. Try again later.") from None
    if not profile or profile.get("role") != "admin":
        raise BackendError("Admin access required.")
    return claims


def create_project(session, title):
    claims = require_user(session)
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise BackendError("Use a project title of 1–120 characters.")
    _, db = _clients()
    ref = db.collection("projects").document()
    ref.set({
        "owner_id": claims["uid"], "title": title.strip(),
        "created_at": firestore.SERVER_TIMESTAMP,
    })
    return ref.id


def list_projects(session):
    claims = require_user(session)
    _, db = _clients()

    projects = (
        db.collection("projects")
        .where(filter=FieldFilter("owner_id", "==", claims["uid"]))
        .stream()
    )

    return [
        {"id": project.id, **project.to_dict()}
        for project in projects
    ]


def get_project(session, project_id):
    claims = require_user(session)
    if not isinstance(project_id, str) or not project_id or "/" in project_id or len(project_id) > 200:
        raise BackendError("Enter a valid project ID.")
    _, db = _clients()
    snapshot = db.collection("projects").document(project_id).get()
    data = snapshot.to_dict() if snapshot.exists else None
    # Use the same message for missing and someone else's project.
    if not data or data.get("owner_id") != claims["uid"]:
        raise BackendError("Project not found or access denied.")
    return {"id": snapshot.id, **data}
