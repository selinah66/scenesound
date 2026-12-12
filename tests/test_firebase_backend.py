"""Offline authorization checks using substitute Firebase/HTTP dependencies.

Run: python -m unittest -v test_firebase_backend.py
These tests do not connect to a Firebase project.
"""
from datetime import datetime, timedelta, timezone
import copy
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


class AlreadyExists(Exception):
    pass


class FieldFilter:
    def __init__(self, field_path, op_string, value):
        self.field_path, self.op_string, self.value = field_path, op_string, value


def load_backend():
    firebase = types.ModuleType("firebase_admin")
    firebase.auth = types.SimpleNamespace(
        verify_id_token=Mock(),
        verify_session_cookie=Mock(),
        create_session_cookie=Mock(),
        revoke_refresh_tokens=Mock(),
        get_user=Mock(),
        get_user_by_email=Mock(),
        update_user=Mock(),
    )
    firebase.credentials = types.SimpleNamespace(Certificate=Mock())
    firebase.firestore = types.SimpleNamespace(SERVER_TIMESTAMP="server timestamp")
    dependencies = {"firebase_admin": firebase,
                    "requests": types.SimpleNamespace(RequestException=RuntimeError, post=Mock()),
                    "google": types.ModuleType("google"),
                    "google.cloud": types.ModuleType("google.cloud"),
                    "google.cloud.firestore_v1": types.ModuleType("google.cloud.firestore_v1"),
                    "google.cloud.firestore_v1.base_query": types.SimpleNamespace(FieldFilter=FieldFilter),
                    "google.api_core": types.ModuleType("google.api_core"),
                    "google.api_core.exceptions": types.SimpleNamespace(AlreadyExists=AlreadyExists)}
    spec = importlib.util.spec_from_file_location(
        "backend_offline", Path(__file__).resolve().parents[1] / "firebase_backend.py"
    )
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, dependencies):
        spec.loader.exec_module(module)
    return module


backend = load_backend()


class Snapshot:
    def __init__(self, key, value):
        self.id, self.value = key, copy.deepcopy(value)
        self.exists = value is not None

    def to_dict(self):
        return copy.deepcopy(self.value)


class Ref:
    def __init__(self, collection, key):
        self.collection, self.id = collection, key

    def get(self):
        return Snapshot(self.id, self.collection.rows.get(self.id))

    def set(self, value):
        self.collection.rows[self.id] = copy.deepcopy(value)

    def create(self, value):
        if self.id in self.collection.rows:
            raise AlreadyExists()
        self.set(value)

    def update(self, value):
        self.collection.rows[self.id].update(value)

    def delete(self):
        self.collection.rows.pop(self.id, None)


class Collection:
    def __init__(self):
        self.rows = {}

    def document(self, key=None):
        return Ref(self, key or f"new-{len(self.rows)}")

    def stream(self):
        return [Snapshot(k, r) for k, r in self.rows.items()]

    def limit(self, count):
        return types.SimpleNamespace(stream=lambda: [Snapshot(k, r) for k, r in list(self.rows.items())[:count]])

    def where(self, *, filter):
        key, operator, value = filter.field_path, filter.op_string, filter.value
        assert operator == "=="
        return types.SimpleNamespace(stream=lambda: [Snapshot(k, r) for k, r in self.rows.items()
                                                     if r.get(key) == value])


class Database:
    def __init__(self):
        self.collections = {}

    def collection(self, name):
        return self.collections.setdefault(name, Collection())


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        self.client_patch = patch.object(backend, "_clients", return_value=("app", self.db))
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        self.claims = {u: {"uid": u, "email": f"{u}@example.test", "email_verified": True,
                           "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())}
                       for u in ("A", "B")}
        backend.auth.verify_id_token.reset_mock(side_effect=True)
        backend.auth.verify_id_token.side_effect = lambda token, **kw: self.claims[token]
        backend.auth.verify_session_cookie.reset_mock(side_effect=True)
        backend.auth.create_session_cookie.reset_mock(side_effect=True)
        backend.auth.revoke_refresh_tokens.reset_mock(side_effect=True)
        backend.auth.get_user.reset_mock(side_effect=True)
        backend.auth.get_user_by_email.reset_mock(side_effect=True)
        backend.auth.update_user.reset_mock(side_effect=True)
        backend.auth.get_user.side_effect = lambda uid, **kw: types.SimpleNamespace(
            uid=uid, email=f"{uid}@example.test", email_verified=True, disabled=False, display_name=uid
        )
        backend.auth.get_user_by_email.side_effect = lambda email, **kw: types.SimpleNamespace(
            uid=email.split("@")[0], email=email, email_verified=True, disabled=False, display_name=email.split("@")[0]
        )
        self.sessions = {}
        for uid in ("A", "B"):
            session = {"id_token": uid, "session_token": "secret-session-" + uid}
            backend._session_ref(self.db, session["session_token"]).set({
                "uid": uid, "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
            })
            self.db.collection("profiles").document(uid).set({"display_name": uid, "role": "client"})
            self.sessions[uid] = session

    def test_owner_comes_from_verified_token(self):
        session = {**self.sessions["A"], "uid": "B", "role": "admin"}
        key = backend.create_project(session, "Scene")
        self.assertEqual(self.db.collection("projects").document(key).get().to_dict()["owner_id"], "A")
        backend.auth.verify_id_token.assert_called_with("A", app="app", check_revoked=True)

    def test_other_user_cannot_open_project_by_id(self):
        key = backend.create_project(self.sessions["A"], "A private scene")
        with self.assertRaisesRegex(backend.BackendError, "access denied"):
            backend.get_project(self.sessions["B"], key)
        self.assertEqual(backend.get_project(self.sessions["A"], key)["title"], "A private scene")

    def test_listing_is_owner_filtered(self):
        backend.create_project(self.sessions["A"], "A scene")
        backend.create_project(self.sessions["B"], "B scene")
        self.assertEqual([p["title"] for p in backend.list_projects(self.sessions["B"])], ["B scene"])

    def test_logout_invalidates_current_server_session_only(self):
        old_session = dict(self.sessions["A"])
        backend.sign_out(old_session)
        with self.assertRaises(backend.BackendError):
            backend.create_project(old_session, "After logout")
        self.assertEqual(backend.require_user(self.sessions["B"])["uid"], "B")

    def test_copied_session_for_other_uid_is_rejected(self):
        forged = {"id_token": "B", "session_token": self.sessions["A"]["session_token"]}
        with self.assertRaises(backend.BackendError):
            backend.list_projects(forged)

    def test_expired_or_unverified_sessions_are_rejected(self):
        backend._session_ref(self.db, self.sessions["A"]["session_token"]).update({
            "expires_at": datetime.now(timezone.utc) - timedelta(seconds=1),
        })
        with self.assertRaises(backend.BackendError):
            backend.list_projects(self.sessions["A"])
        backend.auth.verify_id_token.side_effect = ValueError("invalid token")
        with self.assertRaises(backend.BackendError):
            backend.list_projects(self.sessions["B"])

    def test_profile_edit_preserves_role(self):
        self.db.collection("profiles").document("A").update({"role": "admin"})
        backend.update_display_name(self.sessions["A"], "Selina")
        profile = backend.get_profile(self.sessions["A"])
        self.assertEqual(profile["display_name"], "Selina")
        self.assertEqual(profile["role"], "admin")

    def test_login_preserves_existing_profile_and_omits_password(self):
        self.db.collection("profiles").document("A").update({"role": "admin"})
        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"idToken": "A"})
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            session = backend.sign_in("A@example.test", "example-password")
        self.assertEqual(set(session), {"id_token", "session_token"})
        self.assertEqual(backend.get_profile(session)["role"], "admin")
        saved = backend._session_ref(self.db, session["session_token"]).get().to_dict()
        self.assertNotIn("id_token", saved)
        self.assertNotIn("password", saved)

    def test_client_cannot_forge_admin_role_or_other_user_id(self):
        forged = {**self.sessions["A"], "role": "admin", "uid": "B"}
        self.db.collection("profiles").document("B").update({"role": "admin"})
        with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
            backend.require_admin(forged)

    def test_admin_guard_returns_verified_identity(self):
        self.db.collection("profiles").document("A").update({"role": "admin"})
        claims = backend.require_admin(self.sessions["A"])
        self.assertEqual(claims["uid"], "A")
        backend.auth.verify_id_token.assert_called_with("A", app="app", check_revoked=True)

    def test_admin_role_is_reread_and_demotion_takes_effect(self):
        self.db.collection("profiles").document("A").update({"role": "admin"})
        backend.require_admin(self.sessions["A"])
        self.db.collection("profiles").document("A").update({"role": "client"})
        with self.assertRaises(backend.BackendError):
            backend.require_admin(self.sessions["A"])

    def test_missing_profile_and_role_read_error_deny_admin_access(self):
        self.db.collection("profiles").document("A").delete()
        with self.assertRaises(backend.BackendError):
            backend.require_admin(self.sessions["A"])
        with patch.object(Ref, "get", side_effect=RuntimeError("database unavailable")):
            with patch.object(backend, "require_user", return_value=self.claims["A"]):
                with self.assertRaisesRegex(backend.BackendError, "could not be verified"):
                    backend.require_admin(self.sessions["A"])

    def test_signed_out_expired_and_revoked_admin_sessions_are_rejected(self):
        self.db.collection("profiles").document("A").update({"role": "admin"})
        with self.assertRaises(backend.BackendError):
            backend.require_admin(None)
        backend._session_ref(self.db, self.sessions["A"]["session_token"]).update({
            "expires_at": datetime.now(timezone.utc) - timedelta(seconds=1),
        })
        with self.assertRaises(backend.BackendError):
            backend.require_admin(self.sessions["A"])
        backend.auth.verify_id_token.side_effect = ValueError("revoked token")
        with self.assertRaises(backend.BackendError):
            backend.require_admin(self.sessions["A"])

    def test_admin_role_does_not_bypass_private_project_ownership(self):
        key = backend.create_project(self.sessions["B"], "B private scene")
        self.db.collection("profiles").document("A").update({"role": "admin"})
        backend.require_admin(self.sessions["A"])
        with self.assertRaises(backend.BackendError):
            backend.get_project(self.sessions["A"], key)

    def test_unverified_signin_is_rejected_without_creating_session(self):
        self.claims["A"]["email_verified"] = False
        backend.requests.post.reset_mock()
        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"idToken": "A"})
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        before_sessions = dict(self.db.collection("scenesound_sessions").rows)
        with patch.dict(sys.modules, {"streamlit": st}):
            with self.assertRaises(backend.EmailNotVerifiedError) as ctx:
                backend.sign_in("A@example.test", "example-password")
        self.assertEqual(ctx.exception.email, "A@example.test")
        self.assertEqual(ctx.exception.id_token, "A")
        self.assertEqual(self.db.collection("scenesound_sessions").rows, before_sessions)

    def test_unverified_token_is_rejected_by_require_user(self):
        self.claims["A"]["email_verified"] = False
        with self.assertRaises(backend.EmailNotVerifiedError):
            backend.require_user(self.sessions["A"])

    def test_signup_sends_verification_email_and_requires_verification(self):
        self.claims["new"] = {
            "uid": "new",
            "email": "new@example.test",
            "email_verified": False,
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
        backend.requests.post.reset_mock()
        backend.requests.post.side_effect = [
            Mock(status_code=200, json=lambda: {"idToken": "new"}),
            Mock(status_code=200, json=lambda: {"email": "new@example.test"}),
        ]
        self.addCleanup(lambda: setattr(backend.requests.post, "side_effect", None))
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            result = backend.sign_up("new@example.test", "strong-password", "New User")
        self.assertTrue(result["verification_required"])
        self.assertTrue(result["verification_sent"])
        self.assertEqual(result["email"], "new@example.test")
        self.assertNotIn("session_token", result)
        self.assertEqual(
            self.db.collection("profiles").document("new").get().to_dict()["role"],
            "client",
        )
        urls = [call.args[0] for call in backend.requests.post.call_args_list]
        self.assertTrue(urls[0].endswith("accounts:signUp"))
        self.assertTrue(urls[1].endswith("accounts:sendOobCode"))
        self.assertEqual(backend.requests.post.call_args_list[1].kwargs["json"]["requestType"], "VERIFY_EMAIL")
        with self.assertRaises(backend.BackendError):
            backend.require_user(result)

    def test_signup_reports_email_delivery_error_without_dropping_verification_state(self):
        self.claims["new2"] = {
            "uid": "new2",
            "email": "new2@example.test",
            "email_verified": False,
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
        backend.requests.post.reset_mock()
        backend.requests.post.side_effect = [
            Mock(status_code=200, json=lambda: {"idToken": "new2"}),
            Mock(status_code=400, json=lambda: {"error": {"message": "TOO_MANY_ATTEMPTS_TRY_LATER"}}),
        ]
        self.addCleanup(lambda: setattr(backend.requests.post, "side_effect", None))
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            result = backend.sign_up("new2@example.test", "strong-password")
        self.assertTrue(result["verification_required"])
        self.assertFalse(result["verification_sent"])
        self.assertIn("Too many verification emails", result["verification_error"])

    def test_is_email_verified_reads_lookup_response(self):
        backend.requests.post.reset_mock()
        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"users": [{"emailVerified": True}]})
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            self.assertTrue(backend.is_email_verified("A"))
        self.assertTrue(backend.requests.post.call_args.args[0].endswith("accounts:lookup"))

    def test_httponly_session_cookie_creation_verification_and_revocation(self):
        backend.auth.create_session_cookie.return_value = "cookie-val"
        backend.auth.verify_session_cookie.side_effect = lambda cookie, **kw: self.claims["A"]
        cookie = backend.create_session_cookie("A", expires_in_seconds=3600)
        self.assertEqual(cookie, "cookie-val")
        claims = backend.require_user({"session_cookie": cookie})
        self.assertEqual(claims["uid"], "A")
        self.claims["A"]["email_verified"] = False
        with self.assertRaises(backend.EmailNotVerifiedError):
            backend.require_user({"session_cookie": cookie})
        self.claims["A"]["email_verified"] = True
        backend.sign_out({"session_cookie": cookie})
        backend.auth.revoke_refresh_tokens.assert_called_with("A", app="app")
        with self.assertRaisesRegex(backend.BackendError, "session has ended"):
            backend.require_user({"session_cookie": cookie})

    def test_login_rate_limits_account_after_max_failures_and_resets_on_success(self):
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        backend.requests.post.reset_mock()
        backend.requests.post.return_value = Mock(status_code=400, json=lambda: {"error": {"message": "INVALID_PASSWORD"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            for _ in range(backend.LOGIN_MAX_ATTEMPTS):
                with self.assertRaisesRegex(backend.BackendError, "Sign-in failed"):
                    backend.sign_in("A@example.test", "wrong-password")
            self.assertEqual(backend.requests.post.call_count, backend.LOGIN_MAX_ATTEMPTS)
            with self.assertRaises(backend.LoginRateLimitError):
                backend.sign_in("a@example.test", "example-password")
            self.assertEqual(backend.requests.post.call_count, backend.LOGIN_MAX_ATTEMPTS)
            # Another account with no shared IP is unaffected.
            with self.assertRaisesRegex(backend.BackendError, "Sign-in failed"):
                backend.sign_in("B@example.test", "wrong-password")
            # A successful login before lockout clears prior failure count.
            backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"idToken": "B"})
            session = backend.sign_in("B@example.test", "good-password")
            self.assertEqual(backend.require_user(session)["uid"], "B")
            email_ref = backend._rate_limit_ref(self.db, "email", "b@example.test")
            self.assertFalse(email_ref.get().exists)

    def test_login_rate_limits_by_client_ip_across_accounts(self):
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        backend.requests.post.reset_mock()
        backend.requests.post.return_value = Mock(status_code=400, json=lambda: {"error": {"message": "INVALID_PASSWORD"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            for idx in range(backend.LOGIN_MAX_ATTEMPTS):
                with self.assertRaisesRegex(backend.BackendError, "Sign-in failed"):
                    backend.sign_in(f"user{idx}@example.test", "wrong", client_ip="203.0.113.10")
            self.assertEqual(backend.requests.post.call_count, backend.LOGIN_MAX_ATTEMPTS)
            with self.assertRaises(backend.LoginRateLimitError):
                backend.sign_in("fresh@example.test", "good", client_ip="203.0.113.10")
            self.assertEqual(backend.requests.post.call_count, backend.LOGIN_MAX_ATTEMPTS)

    def test_bootstrap_first_admin_promotes_only_once_by_default(self):
        result = backend.bootstrap_first_admin("A@example.test")
        self.assertEqual(result, {"uid": "A", "email": "A@example.test", "role": "admin"})
        self.assertEqual(self.db.collection("profiles").document("A").get().to_dict()["role"], "admin")
        logs = list(self.db.collection("admin_audit_logs").stream())
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].to_dict()["action"], "bootstrap_first_admin")
        with self.assertRaisesRegex(backend.BackendError, "already exists"):
            backend.bootstrap_first_admin("B@example.test")

    def test_admin_can_list_users_and_change_roles_while_clients_are_denied(self):
        with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
            backend.list_users_for_admin(self.sessions["A"])
        with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
            backend.set_user_role(self.sessions["A"], "B", "admin")

        self.db.collection("profiles").document("A").update({"role": "admin"})
        users = backend.list_users_for_admin(self.sessions["A"])
        self.assertEqual({u["uid"] for u in users}, {"A", "B"})

        backend.set_user_role(self.sessions["A"], "B", "admin")
        self.assertEqual(self.db.collection("profiles").document("B").get().to_dict()["role"], "admin")
        backend.set_user_role(self.sessions["A"], "B", "client")
        self.assertEqual(self.db.collection("profiles").document("B").get().to_dict()["role"], "client")

        with self.assertRaisesRegex(backend.BackendError, "own role"):
            backend.set_user_role(self.sessions["A"], "A", "client")
        logs = backend.list_admin_audit_logs(self.sessions["A"])
        self.assertEqual([entry["action"] for entry in logs], ["set_role", "set_role"])

    def test_admin_can_disable_and_reenable_user_and_cannot_disable_self(self):
        with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
            backend.set_user_disabled(self.sessions["A"], "B", True)

        self.db.collection("profiles").document("A").update({"role": "admin"})
        with self.assertRaisesRegex(backend.BackendError, "own admin account"):
            backend.set_user_disabled(self.sessions["A"], "A", True)

        backend.set_user_disabled(self.sessions["A"], "B", True)
        backend.auth.update_user.assert_called_with("B", disabled=True, app="app")
        backend.auth.revoke_refresh_tokens.assert_called_with("B", app="app")
        with self.assertRaisesRegex(backend.BackendError, "disabled"):
            backend.require_user(self.sessions["B"])

        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"idToken": "B"})
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            with self.assertRaisesRegex(backend.BackendError, "disabled"):
                backend.sign_in("B@example.test", "good-password")

        backend.set_user_disabled(self.sessions["A"], "B", False)
        backend.auth.update_user.assert_called_with("B", disabled=False, app="app")
        with patch.dict(sys.modules, {"streamlit": st}):
            session = backend.sign_in("B@example.test", "good-password")
        self.assertEqual(backend.require_user(session)["uid"], "B")

    def test_two_clients_and_admin_security_matrix(self):
        # Set up two client accounts (A, B) and a third user (C) bootstrapped as first admin.
        self.claims["C"] = {
            "uid": "C",
            "email": "C@example.test",
            "email_verified": True,
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
        admin_session = {"id_token": "C", "session_token": "secret-session-C"}
        backend._session_ref(self.db, admin_session["session_token"]).set({
            "uid": "C", "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
        })
        self.db.collection("profiles").document("C").set({"display_name": "Admin C", "role": "client"})
        boot = backend.bootstrap_first_admin("C@example.test")
        self.assertEqual(boot["role"], "admin")

        # Privacy: clients are isolated from each other, and admin cannot bypass project ownership.
        proj_a = backend.create_project(self.sessions["A"], "Client A Scene")
        proj_b = backend.create_project(self.sessions["B"], "Client B Scene")
        with self.assertRaisesRegex(backend.BackendError, "access denied"):
            backend.get_project(self.sessions["B"], proj_a)
        with self.assertRaisesRegex(backend.BackendError, "access denied"):
            backend.get_project(self.sessions["A"], proj_b)
        with self.assertRaisesRegex(backend.BackendError, "access denied"):
            backend.get_project(admin_session, proj_a)

        # Unauthorized access: clients (even with forged client fields) are denied admin actions.
        forged_client = {**self.sessions["A"], "role": "admin", "uid": "C"}
        for action in (
            lambda: backend.require_admin(forged_client),
            lambda: backend.list_users_for_admin(self.sessions["B"]),
            lambda: backend.set_user_role(self.sessions["A"], "B", "admin"),
            lambda: backend.set_user_disabled(self.sessions["B"], "A", True),
            lambda: backend.list_admin_audit_logs(self.sessions["A"]),
        ):
            with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
                action()

        # Role promotion and demotion: demoted user loses admin access on the very next check.
        backend.set_user_role(admin_session, "B", "admin")
        self.assertEqual(len(backend.list_users_for_admin(self.sessions["B"])), 3)
        backend.set_user_role(admin_session, "B", "client")
        with self.assertRaisesRegex(backend.BackendError, "Admin access required"):
            backend.list_users_for_admin(self.sessions["B"])

        # Disabled account: revokes tokens, clears server sessions, and blocks require_user & sign_in.
        backend.set_user_disabled(admin_session, "B", True)
        backend.auth.revoke_refresh_tokens.assert_called_with("B", app="app")
        self.assertFalse(backend._session_ref(self.db, self.sessions["B"]["session_token"]).get().exists)
        with self.assertRaisesRegex(backend.BackendError, "disabled"):
            backend.require_user(self.sessions["B"])
        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"idToken": "B"})
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        with patch.dict(sys.modules, {"streamlit": st}):
            with self.assertRaisesRegex(backend.BackendError, "disabled"):
                backend.sign_in("B@example.test", "good-password")
        backend.set_user_disabled(admin_session, "B", False)
        with patch.dict(sys.modules, {"streamlit": st}):
            re_signed = backend.sign_in("B@example.test", "good-password")
        self.assertEqual(backend.require_user(re_signed)["uid"], "B")

        # Logout, expired session, and revoked HttpOnly cookie invalidation.
        backend.sign_out(self.sessions["A"])
        with self.assertRaises(backend.BackendError):
            backend.get_project(self.sessions["A"], proj_a)
        backend._session_ref(self.db, re_signed["session_token"]).update({
            "expires_at": datetime.now(timezone.utc) - timedelta(seconds=1),
        })
        with self.assertRaises(backend.BackendError):
            backend.require_user(re_signed)
        backend.auth.create_session_cookie.return_value = "admin-cookie"
        backend.auth.verify_session_cookie.side_effect = lambda cookie, **kw: self.claims["C"]
        cookie = backend.create_session_cookie("C", expires_in_seconds=3600)
        self.assertEqual(backend.require_admin({"session_cookie": cookie})["uid"], "C")
        backend.sign_out({"session_cookie": cookie})
        with self.assertRaisesRegex(backend.BackendError, "session has ended"):
            backend.require_admin({"session_cookie": cookie})

    def test_password_reset_does_not_leak_unregistered_email(self):
        st = types.SimpleNamespace(secrets={"firebase": {"web_api_key": "public-project-key"}})
        backend.requests.post.side_effect = None
        backend.requests.post.return_value = Mock(status_code=200, json=lambda: {"email": "a@example.test"})
        with patch.dict(sys.modules, {"streamlit": st}):
            msg_ok = backend.send_password_reset_email("a@example.test")
        backend.requests.post.return_value = Mock(
            status_code=400,
            json=lambda: {"error": {"message": "EMAIL_NOT_FOUND"}},
        )
        with patch.dict(sys.modules, {"streamlit": st}):
            msg_missing = backend.send_password_reset_email("missing@example.test")
        self.assertEqual(msg_ok, msg_missing)
        with patch.dict(sys.modules, {"streamlit": st}):
            with self.assertRaisesRegex(backend.BackendError, "valid email"):
                backend.send_password_reset_email("not-an-email")

    def test_request_cache_deduplicates_within_render_and_logout_skips_duplicate_revoke(self):
        project_id = backend.create_project(self.sessions["A"], "Cached Scene")
        backend.auth.verify_id_token.reset_mock()
        with backend.request_cache():
            self.assertEqual(backend.require_user(self.sessions["A"])["uid"], "A")
            self.assertEqual(backend.get_profile(self.sessions["A"])["display_name"], "A")
            self.assertEqual(backend.get_project(self.sessions["A"], project_id)["title"], "Cached Scene")
            self.assertEqual(backend.get_project(self.sessions["A"], project_id)["title"], "Cached Scene")
            self.assertEqual(backend.auth.verify_id_token.call_count, 1)
            backend.update_display_name(self.sessions["A"], "Updated A")
            self.assertEqual(backend.get_profile(self.sessions["A"])["display_name"], "Updated A")
            self.assertEqual(backend.auth.verify_id_token.call_count, 2)

        # Outside request_cache(), each call verifies fresh.
        backend.require_user(self.sessions["A"])
        self.assertEqual(backend.auth.verify_id_token.call_count, 3)

        # Duplicate cookie sign_out (Streamlit _log_out + /auth/logout) revokes tokens only once.
        backend.auth.create_session_cookie.return_value = "cookie-dup"
        backend.auth.verify_session_cookie.side_effect = lambda cookie, **kw: self.claims["A"]
        backend.auth.revoke_refresh_tokens.reset_mock()
        cookie = backend.create_session_cookie("A", expires_in_seconds=3600)
        backend.sign_out({"session_cookie": cookie})
        backend.sign_out({"session_cookie": cookie})
        backend.auth.revoke_refresh_tokens.assert_called_once_with("A", app="app")


if __name__ == "__main__":
    unittest.main()
