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


if __name__ == "__main__":
    unittest.main()
