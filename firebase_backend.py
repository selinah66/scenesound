"""Server-side Firebase login, profiles, and owner-only project access.

Keep service credentials on the Streamlit server. Do not expose this module's
privileged database client to user-selected arbitrary database operations.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import json
import os
import secrets

import firebase_admin
from firebase_admin import auth, credentials, firestore
from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore_v1.base_query import FieldFilter

import requests


class BackendError(RuntimeError):
    """A safe message for the demonstration interface."""


class LoginRateLimitError(BackendError):
    """Raised when too many failed sign-in attempts occurred recently."""


LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 60
LOGIN_LOCKOUT_SECONDS = 300
VALID_ROLES = {"client", "admin"}
_REQUEST_CACHE: ContextVar[dict | None] = ContextVar("_REQUEST_CACHE", default=None)


def _clear_request_cache():
    cache = _REQUEST_CACHE.get()
    if cache is not None:
        cache["users"].clear()
        cache["profiles"].clear()
        cache["projects"].clear()


@contextmanager
def request_cache():
    """Deduplicate repeated user/profile/project checks within a single page render."""
    token = _REQUEST_CACHE.set({"users": {}, "profiles": {}, "projects": {}})
    try:
        yield
    finally:
        _REQUEST_CACHE.reset(token)


def _session_cache_key(session):
    if not isinstance(session, dict):
        return None
    cookie = session.get("session_cookie")
    if isinstance(cookie, str) and cookie:
        return ("cookie", cookie, session.get("session_token"))
    token, session_token = session.get("id_token"), session.get("session_token")
    if isinstance(token, str) and isinstance(session_token, str) and token and session_token:
        return ("token", token, session_token)
    return None


class EmailNotVerifiedError(BackendError):
    """Raised when a valid account has not yet verified its email address."""

    def __init__(self, message, *, email="", id_token=None):
        super().__init__(message)
        self.email = email
        self.id_token = id_token


@lru_cache(maxsize=1)
def _clients():
    # Only a privileged, stateless SDK client is shared. Never cache user login.
    try:
        app = firebase_admin.get_app("scenesound")
    except ValueError:
        try:
            raw_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
            if raw_json is None:
                import streamlit as st
                raw_json = st.secrets["firebase"]["service_account_json"]
            info = json.loads(raw_json)
            credential = credentials.Certificate(info)
        except Exception:
            raise BackendError("Check the Firebase service-account JSON in Streamlit Secrets.") from None
        app = firebase_admin.initialize_app(credential, name="scenesound")
    return app, firestore.client(app=app)


def _firebase_api_key(missing_message="Add web_api_key inside your existing [firebase] Secrets section."):
    env_key = os.environ.get("FIREBASE_WEB_API_KEY")
    if isinstance(env_key, str) and env_key.strip():
        return env_key.strip()
    import streamlit as st

    try:
        return st.secrets["firebase"]["web_api_key"]
    except Exception:
        raise BackendError(missing_message) from None


def _session_ref(db, session_token):
    return db.collection("scenesound_sessions").document(
        sha256(session_token.encode("utf-8")).hexdigest()
    )


def _revoked_cookie_ref(db, session_cookie):
    return db.collection("revoked_session_cookies").document(
        sha256(session_cookie.encode("utf-8")).hexdigest()
    )


def _rate_limit_ref(db, kind, identifier):
    return db.collection("login_rate_limits").document(
        sha256(f"{kind}:{identifier}".encode("utf-8")).hexdigest()
    )


def _rate_limit_keys(email, client_ip=None):
    keys = [("email", email.strip().casefold())]
    if isinstance(client_ip, str) and client_ip.strip():
        keys.append(("ip", client_ip.strip()))
    return keys


def _as_utc(value):
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _check_login_rate_limit(db, keys, *, now=None):
    current = now or datetime.now(timezone.utc)
    for kind, identifier in keys:
        snapshot = _rate_limit_ref(db, kind, identifier).get()
        data = snapshot.to_dict() if snapshot.exists else None
        if not isinstance(data, dict):
            continue
        locked_until = _as_utc(data.get("locked_until"))
        if locked_until and locked_until > current:
            wait_seconds = max(1, int((locked_until - current).total_seconds()))
            wait_minutes = max(1, (wait_seconds + 59) // 60)
            unit = "minute" if wait_minutes == 1 else "minutes"
            raise LoginRateLimitError(
                f"Too many failed login attempts. Please wait {wait_minutes} {unit} and try again."
            )


def _record_login_failure(db, keys, *, now=None):
    current = now or datetime.now(timezone.utc)
    for kind, identifier in keys:
        ref = _rate_limit_ref(db, kind, identifier)
        snapshot = ref.get()
        data = snapshot.to_dict() if snapshot.exists else None
        window_start = _as_utc(data.get("window_start")) if isinstance(data, dict) else None
        count = data.get("count", 0) if isinstance(data, dict) else 0
        if (not isinstance(count, int) or window_start is None
                or (current - window_start).total_seconds() > LOGIN_WINDOW_SECONDS):
            count = 1
            window_start = current
        else:
            count += 1
        locked_until = (
            current + timedelta(seconds=LOGIN_LOCKOUT_SECONDS)
            if count >= LOGIN_MAX_ATTEMPTS
            else None
        )
        ref.set({
            "count": count,
            "window_start": window_start,
            "locked_until": locked_until,
            "updated_at": current,
        })


def _clear_login_failures(db, keys):
    for kind, identifier in keys:
        if kind == "email":
            _rate_limit_ref(db, kind, identifier).delete()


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


def send_password_reset_email(email):
    """Send a Firebase password-reset email without revealing whether the address exists."""
    if not isinstance(email, str) or "@" not in email or len(email.strip()) > 254:
        raise BackendError("Enter a valid email address.")
    api_key = _firebase_api_key("Password reset is unavailable. Ask the team to check Firebase configuration.")
    cleaned = email.strip()
    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode",
            params={"key": api_key},
            json={"requestType": "PASSWORD_RESET", "email": cleaned},
            timeout=(5, 20),
        )
    except requests.RequestException:
        raise BackendError("Could not reach Firebase Authentication. Try again later.") from None
    if response.status_code != 200:
        message = ""
        try:
            message = str(response.json().get("error", {}).get("message", ""))
        except Exception:
            message = ""
        if "TOO_MANY_ATTEMPTS_TRY_LATER" in message:
            raise BackendError("Too many password reset requests. Wait a few minutes and try again.")
        if "EMAIL_NOT_FOUND" not in message:
            raise BackendError("Could not send password reset email. Check Firebase configuration.")
    return "If an account exists for that email, a password reset link has been sent."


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


def sign_in(email, password, *, client_ip=None):
    """Verify credentials and email verification with Firebase, then create a revocable app session."""
    if not isinstance(email, str) or not email.strip() or not password:
        raise BackendError("Enter your email and password.")
    api_key = _firebase_api_key()
    app, db = _clients()
    keys = _rate_limit_keys(email, client_ip)
    _check_login_rate_limit(db, keys)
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
        _record_login_failure(db, keys)
        raise BackendError("Sign-in failed. Check your credentials and Email/Password configuration.")
    _clear_login_failures(db, keys)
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
    _check_not_disabled(db, claims["uid"])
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


def _check_not_disabled(db, uid):
    snapshot = db.collection("profiles").document(uid).get()
    profile = snapshot.to_dict() if snapshot.exists else None
    if isinstance(profile, dict) and profile.get("disabled"):
        raise BackendError("This account has been disabled. Contact an administrator.")
    return profile or {}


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
    cache = _REQUEST_CACHE.get()
    cache_key = _session_cache_key(session) if cache is not None else None
    if cache is not None and cache_key in cache["users"]:
        return cache["users"][cache_key]
    session_cookie = session.get("session_cookie")
    if isinstance(session_cookie, str) and session_cookie:
        app, db = _clients()
        if _revoked_cookie_ref(db, session_cookie).get().exists:
            raise BackendError("Your session has ended. Please sign in again.")
        try:
            claims = auth.verify_session_cookie(session_cookie, app=app, check_revoked=True)
        except Exception:
            raise BackendError("Your session could not be verified. Sign in again or retry later.") from None
        if not claims.get("email_verified"):
            raise EmailNotVerifiedError(
                "Verify your email address before accessing your projects.",
                email=claims.get("email", ""),
            )
        profile = _check_not_disabled(db, claims["uid"])
        if session.get("session_token") is not None:
            _verify_server_session(db, session.get("session_token"), claims)
        if cache is not None and cache_key is not None:
            cache["users"][cache_key] = claims
            cache["profiles"][claims["uid"]] = profile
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
    profile = _check_not_disabled(db, claims["uid"])
    _verify_server_session(db, session_token, claims)
    if cache is not None and cache_key is not None:
        cache["users"][cache_key] = claims
        cache["profiles"][claims["uid"]] = profile
    return claims


def sign_out(session):
    """Invalidate this app session on the server; other devices are unaffected."""
    _clear_request_cache()
    if isinstance(session, dict) and isinstance(session.get("session_token"), str):
        _, db = _clients()
        _session_ref(db, session["session_token"]).delete()
    elif isinstance(session, dict) and isinstance(session.get("session_cookie"), str) and session["session_cookie"]:
        app, db = _clients()
        ref = _revoked_cookie_ref(db, session["session_cookie"])
        if hasattr(ref, "create"):
            try:
                ref.create({"revoked_at": datetime.now(timezone.utc)})
            except AlreadyExists:
                return
        else:
            ref.set({"revoked_at": datetime.now(timezone.utc)})
        try:
            claims = auth.verify_session_cookie(session["session_cookie"], app=app, check_revoked=False)
            auth.revoke_refresh_tokens(claims["uid"], app=app)
        except Exception:
            pass


def get_profile(session):
    claims = require_user(session)
    cache = _REQUEST_CACHE.get()
    if cache is not None and claims["uid"] in cache["profiles"]:
        return {"email": claims.get("email", ""), **cache["profiles"][claims["uid"]]}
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
    _clear_request_cache()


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


def _validate_target_uid(target_uid):
    if not isinstance(target_uid, str) or not target_uid.strip() or "/" in target_uid or len(target_uid.strip()) > 200:
        raise BackendError("Choose a valid user account.")
    return target_uid.strip()


def _write_admin_audit(db, actor_uid, action, target_uid, **details):
    db.collection("admin_audit_logs").document().set({
        "actor_uid": actor_uid,
        "action": action,
        "target_uid": target_uid,
        **details,
        "created_at": firestore.SERVER_TIMESTAMP,
    })


def bootstrap_first_admin(identifier, *, by_uid=False, allow_additional=False):
    """CLI-only helper to promote the first admin account; never expose in UI."""
    if not isinstance(identifier, str) or not identifier.strip():
        raise BackendError("Provide a user email address or UID.")
    app, db = _clients()
    existing_admins = list(
        db.collection("profiles")
        .where(filter=FieldFilter("role", "==", "admin"))
        .stream()
    )
    if existing_admins and not allow_additional:
        raise BackendError(
            "An admin account already exists. Use an existing admin account to manage roles."
        )
    try:
        user = (
            auth.get_user(identifier.strip(), app=app)
            if by_uid
            else auth.get_user_by_email(identifier.strip(), app=app)
        )
    except Exception:
        raise BackendError("No Firebase Authentication user matched that email or UID.") from None
    if getattr(user, "disabled", False):
        raise BackendError("Cannot promote a disabled account.")
    _ensure_profile({"uid": user.uid}, db, getattr(user, "display_name", "") or "")
    db.collection("profiles").document(user.uid).update({
        "role": "admin",
        "disabled": False,
        "updated_at": firestore.SERVER_TIMESTAMP,
    })
    _write_admin_audit(
        db,
        "setup_script",
        "bootstrap_first_admin",
        user.uid,
        email=getattr(user, "email", "") or "",
    )
    return {"uid": user.uid, "email": getattr(user, "email", "") or "", "role": "admin"}


def list_users_for_admin(session, *, limit=100):
    """Return bounded user profiles for the verified admin dashboard."""
    require_admin(session)
    if type(limit) is not int or not 1 <= limit <= 200:
        raise BackendError("Choose a user listing limit between 1 and 200.")
    app, db = _clients()
    profiles_col = db.collection("profiles")
    query = profiles_col.limit(limit) if hasattr(profiles_col, "limit") else profiles_col
    snapshots = list(query.stream())
    users = []
    for snap in snapshots:
        data = snap.to_dict() or {}
        email = ""
        email_verified = None
        auth_disabled = False
        try:
            record = auth.get_user(snap.id, app=app)
            email = getattr(record, "email", "") or ""
            email_verified = getattr(record, "email_verified", None)
            auth_disabled = bool(getattr(record, "disabled", False))
        except Exception:
            pass
        users.append({
            "uid": snap.id,
            "email": email,
            "display_name": data.get("display_name", ""),
            "role": data.get("role", "client"),
            "disabled": bool(data.get("disabled", False) or auth_disabled),
            "email_verified": email_verified,
        })
    return users


def set_user_role(session, target_uid, new_role):
    """Change a user's role between client and admin after verifying admin permissions."""
    claims = require_admin(session)
    uid = _validate_target_uid(target_uid)
    if new_role not in VALID_ROLES:
        raise BackendError("Choose either 'client' or 'admin' for the role.")
    if uid == claims["uid"] and new_role != "admin":
        raise BackendError("Ask another admin before changing your own role.")
    _, db = _clients()
    ref = db.collection("profiles").document(uid)
    snapshot = ref.get()
    if not snapshot.exists:
        raise BackendError("User account not found.")
    previous_role = (snapshot.to_dict() or {}).get("role", "client")
    ref.update({"role": new_role, "updated_at": firestore.SERVER_TIMESTAMP})
    _clear_request_cache()
    _write_admin_audit(
        db,
        claims["uid"],
        "set_role",
        uid,
        previous_role=previous_role,
        new_role=new_role,
    )
    return {"uid": uid, "role": new_role}


def set_user_disabled(session, target_uid, disabled):
    """Disable or re-enable a user account in Firebase Auth and Firestore, revoking active sessions."""
    claims = require_admin(session)
    uid = _validate_target_uid(target_uid)
    if not isinstance(disabled, bool):
        raise BackendError("Specify whether the account should be disabled or enabled.")
    if uid == claims["uid"] and disabled:
        raise BackendError("You cannot disable your own admin account.")
    app, db = _clients()
    ref = db.collection("profiles").document(uid)
    snapshot = ref.get()
    if not snapshot.exists:
        raise BackendError("User account not found.")
    try:
        auth.update_user(uid, disabled=disabled, app=app)
        if disabled:
            auth.revoke_refresh_tokens(uid, app=app)
    except Exception:
        raise BackendError("Could not update account status in Firebase Authentication.") from None
    if disabled:
        active_sessions = (
            db.collection("scenesound_sessions")
            .where(filter=FieldFilter("uid", "==", uid))
            .stream()
        )
        for sess in active_sessions:
            db.collection("scenesound_sessions").document(sess.id).delete()
    ref.update({"disabled": disabled, "updated_at": firestore.SERVER_TIMESTAMP})
    _clear_request_cache()
    _write_admin_audit(
        db,
        claims["uid"],
        "disable_account" if disabled else "enable_account",
        uid,
        disabled=disabled,
    )
    return {"uid": uid, "disabled": disabled}


def list_admin_audit_logs(session, *, limit=25):
    """Return recent admin actions for accountability."""
    require_admin(session)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BackendError("Choose an audit log limit between 1 and 100.")
    _, db = _clients()
    col = db.collection("admin_audit_logs")
    if hasattr(col, "order_by"):
        query = col.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
    elif hasattr(col, "limit"):
        query = col.limit(limit)
    else:
        query = col
    return [
        {"id": snap.id, **(snap.to_dict() or {})}
        for snap in query.stream()
    ]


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
    cache = _REQUEST_CACHE.get()
    cache_key = (claims["uid"], project_id) if cache is not None else None
    if cache is not None and cache_key in cache["projects"]:
        return dict(cache["projects"][cache_key])
    _, db = _clients()
    snapshot = db.collection("projects").document(project_id).get()
    data = snapshot.to_dict() if snapshot.exists else None
    # Use the same message for missing and someone else's project.
    if not data or data.get("owner_id") != claims["uid"]:
        raise BackendError("Project not found or access denied.")
    project = {"id": snapshot.id, **data}
    if cache is not None and cache_key is not None:
        cache["projects"][cache_key] = dict(project)
    return project
