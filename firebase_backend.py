"""Server-side Firebase login, profiles, and owner-only project access.

Keep service credentials on the Streamlit server. Do not expose this module's
privileged database client to user-selected arbitrary database operations.
"""
from datetime import datetime, timedelta, timezone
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


class EmailNotVerifiedError(BackendError):
    """Raised when a valid account has not yet verified its email address."""

    def __init__(self, message, *, email="", id_token=None):
        super().__init__(message)
        self.email = email
        self.id_token = id_token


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


def _firebase_api_key(missing_message="Add web_api_key inside your existing [firebase] Secrets section."):
    import streamlit as st

    try:
        return st.secrets["firebase"]["web_api_key"]
    except Exception:
        raise BackendError(missing_message) from None


def _session_ref(db, session_token):
    return db.collection("scenesound_sessions").document(
        sha256(session_token.encode("utf-8")).hexdigest()
    )


def _ensure_profile(claims, db, display_name=""):
    uid = claims["uid"]
    profile_ref = db.collection("profiles").document(uid)
    try:
        profile_ref.create({
            "display_name": display_name, "role": "client", "created_at": firestore.SERVER_TIMESTAMP,
        })
    except AlreadyExists:
        pass  # Signing in again must not replace an existing role or profile.
    return uid


def send_verification_email(id_token):
    """Send a Firebase email-verification link for the account matching id_token."""
    if not isinstance(id_token, str) or not id_token.strip():
        raise BackendError("Sign in again to request a new verification email.")
    api_key = _firebase_api_key("Verification email is unavailable. Ask the team to check Firebase configuration.")
    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode",
            params={"key": api_key},
            json={"requestType": "VERIFY_EMAIL", "idToken": id_token},
            timeout=(5, 20),
        )
    except requests.RequestException:
        raise BackendError("Could not reach Firebase Authentication to send the verification email. Try again later.") from None
    if response.status_code != 200:
        message = ""
        try:
            message = str(response.json().get("error", {}).get("message", ""))
        except Exception:
            message = ""
        if "TOO_MANY_ATTEMPTS_TRY_LATER" in message:
            raise BackendError("Too many verification emails were requested. Wait a few minutes, check your spam folder, and try again.")
        raise BackendError("Could not send the verification email. Sign in again to request a new link.")


def is_email_verified(id_token):
    """Return True if Firebase now marks this account's email as verified."""
    if not isinstance(id_token, str) or not id_token.strip():
        raise BackendError("Sign in to check your verification status.")
    api_key = _firebase_api_key("Verification check is unavailable. Ask the team to check Firebase configuration.")
    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:lookup",
            params={"key": api_key},
            json={"idToken": id_token},
            timeout=(5, 20),
        )
    except requests.RequestException:
        raise BackendError("Could not reach Firebase Authentication. Try again later.") from None
    if response.status_code != 200:
        raise BackendError("Your verification session expired. Sign in again to check or resend your link.")
    try:
        users = response.json().get("users") or []
        return bool(users and users[0].get("emailVerified"))
    except Exception:
        raise BackendError("Could not read verification status from Firebase.") from None


def sign_in(email, password):
    """Verify credentials and email verification with Firebase, then create a revocable app session."""
    if not isinstance(email, str) or not email.strip() or not password:
        raise BackendError("Enter your email and password.")
    api_key = _firebase_api_key()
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
    if not claims.get("email_verified"):
        raise EmailNotVerifiedError(
            "Verify your email address before signing in. Check your inbox for the verification link, or resend it below.",
            email=claims.get("email") or email.strip(),
            id_token=id_token,
        )
    return _create_session(claims, db, id_token=id_token)


def _create_session(claims, db, display_name="", *, id_token):
    uid = _ensure_profile(claims, db, display_name)
    session_token = secrets.token_urlsafe(32)
    _session_ref(db, session_token).set({
        "uid": uid,
        "expires_at": datetime.fromtimestamp(claims["exp"], tz=timezone.utc),
        "created_at": firestore.SERVER_TIMESTAMP,
    })
    # No password or refresh token is stored. Reauthentication is required on expiry.
    return {"id_token": id_token, "session_token": session_token}


def create_session_cookie(id_token, *, expires_in_seconds=43200):
    """Exchange a verified Firebase ID token for a Firebase session cookie for HttpOnly+Secure proxy delivery."""
    if not isinstance(id_token, str) or not id_token.strip():
        raise BackendError("A verified Firebase sign-in is required.")
    if not 300 <= int(expires_in_seconds) <= 1209600:
        raise BackendError("Session cookie lifetime must be between 5 minutes and 14 days.")
    app, db = _clients()
    try:
        claims = auth.verify_id_token(id_token, app=app, check_revoked=True)
    except Exception:
        raise BackendError("Firebase could not verify this sign-in.") from None
    if not claims.get("email_verified"):
        raise EmailNotVerifiedError(
            "Verify your email address before creating a session.",
            email=claims.get("email", ""),
            id_token=id_token,
        )
    _ensure_profile(claims, db)
    return auth.create_session_cookie(
        id_token, expires_in=timedelta(seconds=int(expires_in_seconds)), app=app
    )


def sign_up(email, password, display_name=""):
    """Register through Firebase, create a client profile, and require email verification."""
    if not isinstance(email, str) or "@" not in email or len(email.strip()) > 254:
        raise BackendError("Enter a valid email address.")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise BackendError("Use a password of 8–128 characters.")
    if not isinstance(display_name, str) or len(display_name.strip()) > 80:
        raise BackendError("Keep your display name under 81 characters.")
    api_key = _firebase_api_key("Account creation is unavailable. Ask the team to check Firebase configuration.")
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
        id_token = response.json()["idToken"]
        claims = auth.verify_id_token(id_token, app=app, check_revoked=True)
    except Exception:
        raise BackendError("Your account may exist, but sign-in could not be confirmed. Try signing in.") from None
    _ensure_profile(claims, db, display_name.strip())
    if claims.get("email_verified"):
        return _create_session(claims, db, display_name.strip(), id_token=id_token)
    verification_sent = True
    verification_error = None
    try:
        send_verification_email(id_token)
    except BackendError as error:
        verification_sent = False
        verification_error = str(error)
    return {
        "verification_required": True,
        "email": claims.get("email") or email.strip(),
        "verification_sent": verification_sent,
        "verification_error": verification_error,
        "id_token": id_token,
    }


def _verify_server_session(db, session_token, claims):
    if not isinstance(session_token, str) or not session_token:
        raise BackendError("Your session has ended. Please sign in again.")
    saved = _session_ref(db, session_token).get()
    data = saved.to_dict() if saved.exists else None
    if (not data or data.get("uid") != claims.get("uid")
            or not isinstance(data.get("expires_at"), datetime)
            or data["expires_at"] <= datetime.now(timezone.utc)):
        raise BackendError("Your session has ended. Please sign in again.")


def require_user(session):
    """Verify identity, email verification, and server session before each protected operation."""
    if not isinstance(session, dict):
        raise BackendError("Please sign in.")
    session_cookie = session.get("session_cookie")
    if isinstance(session_cookie, str) and session_cookie:
        app, db = _clients()
        try:
            claims = auth.verify_session_cookie(session_cookie, app=app, check_revoked=True)
        except Exception:
            raise BackendError("Your session could not be verified. Sign in again or retry later.") from None
        if not claims.get("email_verified"):
            raise EmailNotVerifiedError(
                "Verify your email address before accessing your projects.",
                email=claims.get("email", ""),
            )
        if session.get("session_token") is not None:
            _verify_server_session(db, session.get("session_token"), claims)
        return claims
    token, session_token = session.get("id_token"), session.get("session_token")
    if not isinstance(token, str) or not isinstance(session_token, str) or not token or not session_token:
        raise BackendError("Please sign in.")
    app, db = _clients()
    try:
        claims = auth.verify_id_token(token, app=app, check_revoked=True)
    except Exception:
        raise BackendError("Your session could not be verified. Sign in again or retry later.") from None
    if not claims.get("email_verified"):
        raise EmailNotVerifiedError(
            "Verify your email address before accessing your projects.",
            email=claims.get("email", ""),
            id_token=token,
        )
    _verify_server_session(db, session_token, claims)
    return claims


def sign_out(session):
    """Invalidate this app session on the server; other devices are unaffected."""
    if isinstance(session, dict) and isinstance(session.get("session_token"), str):
        _, db = _clients()
        _session_ref(db, session["session_token"]).delete()
    elif isinstance(session, dict) and isinstance(session.get("session_cookie"), str) and session["session_cookie"]:
        app, _ = _clients()
        try:
            claims = auth.verify_session_cookie(session["session_cookie"], app=app, check_revoked=False)
            auth.revoke_refresh_tokens(claims["uid"], app=app)
        except Exception:
            pass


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
