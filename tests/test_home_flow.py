"""Home/account and two-step prompting regressions with service/UI boundaries."""
import base64
import importlib.util
import json
from pathlib import Path
import os
import sys
import time
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

import browser_session as bridge
from studio_state import inputs, set_prompt
from test_backup_rendering import UI as KeyUI, load
from test_studio_pages import app_dependencies

ROOT = Path(__file__).resolve().parents[1]


def session(exp=None):
    payload = base64.urlsafe_b64encode(json.dumps({'exp': exp or time.time() + 1800}).encode()).decode().rstrip('=')
    return {'id_token': f'header.{payload}.signature', 'session_token': 'server-session'}


def acknowledge(command, **values):
    return {'id': command['id'], **values}


class BrowserRestoreTests(TestCase):
    def test_waits_for_matching_read_ack_before_rendering_auth(self):
        state = {}
        self.assertFalse(bridge.sync_browser_session(state, lambda command: None))
        self.assertFalse(bridge.ready(state))
        self.assertFalse(bridge.sync_browser_session(state, lambda command: {'id': 'stale'}))
        self.assertTrue(bridge.sync_browser_session(state, acknowledge))
        self.assertNotIn('firebase_session', state)

    def test_reload_restores_only_credentials_and_candidate_project(self):
        saved = session()
        state = {}
        record = {'schema': 1, 'session': {**saved, 'role': 'admin'}, 'project_id': 'owned', 'uid': 'forged'}
        self.assertTrue(bridge.sync_browser_session(state, lambda command: acknowledge(command, record=record)))
        self.assertEqual(state['firebase_session'], saved)
        self.assertEqual(state['active_project_id'], 'owned')
        self.assertNotIn('firebase_user_id', state)
        self.assertNotIn('role', state)

    def test_expired_token_is_not_restored(self):
        state = {}
        record = {'schema': 1, 'session': session(time.time() - 10)}
        bridge.sync_browser_session(state, lambda command: acknowledge(command, record=record))
        self.assertNotIn('firebase_session', state)

    def test_malformed_credentials_and_project_paths_are_not_trusted(self):
        state = {}
        bridge.sync_browser_session(state, lambda command: acknowledge(command, record={'schema': 1, 'session': {'id_token': []}}))
        self.assertNotIn('firebase_session', state)
        state = {}
        bridge.sync_browser_session(state, lambda command: acknowledge(command, record={'schema': 1, 'session': session(), 'project_id': '../private'}))
        self.assertNotIn('active_project_id', state)

    def test_logout_clear_ignores_an_old_read_response(self):
        state = {}
        bridge.sync_browser_session(state, lambda command: None)
        old_id = state['_auth_bridge_command']['id']
        bridge.queue_clear(state)
        self.assertFalse(bridge.sync_browser_session(state, lambda command: {'id': old_id, 'record': {'schema': 1, 'session': session()}}))
        self.assertNotIn('firebase_session', state)
        self.assertTrue(bridge.sync_browser_session(state, acknowledge))
        self.assertNotIn('firebase_session', state)

    def test_write_ack_cannot_replace_current_account(self):
        current = session()
        state = {'firebase_session': current}
        bridge.queue_save(state, current, 'p')
        bridge.sync_browser_session(state, lambda command: acknowledge(command, record={'schema': 1, 'session': {'id_token': 'other', 'session_token': 'other'}}))
        self.assertEqual(state['firebase_session'], current)

    def test_denied_storage_keeps_current_visit_signed_in(self):
        state = {'firebase_session': session()}
        self.assertTrue(bridge.sync_browser_session(state, lambda command: acknowledge(command, error='storage_unavailable')))
        self.assertIn('firebase_session', state)
        self.assertIn('_auth_bridge_notice', state)

    def test_manual_signin_fallback_does_not_restore_a_late_old_account(self):
        state = {'_auth_bridge_bypass': True}
        bridge.sync_browser_session(state, lambda command: acknowledge(command, record={'schema': 1, 'session': session()}))
        self.assertNotIn('firebase_session', state)
        self.assertTrue(bridge.ready(state))

    def test_ack_survives_workspace_reset_without_copying_private_media(self):
        state = {'firebase_session': session()}
        bridge.sync_browser_session(state, acknowledge)
        state['audio_result'] = b'private'
        kept = bridge.bridge_state(state)
        self.assertNotIn('audio_result', kept)
        reset = {**kept, 'firebase_session': state['firebase_session']}
        self.assertTrue(bridge.sync_browser_session(reset, lambda command: None))

    def test_httponly_cookie_restores_session_without_session_storage(self):
        state = {}
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should not run'))
        self.assertTrue(bridge.sync_browser_session(state, renderer, cookies={'scenesound_session': 'cookie-abc'}))
        self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-abc'})
        self.assertTrue(bridge.ready(state))
        renderer.assert_not_called()

    def test_httponly_cookie_reload_restores_project_from_query_params(self):
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should not run'))
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            state = {}
            self.assertTrue(
                bridge.sync_browser_session(
                    state,
                    renderer,
                    cookies={'scenesound_session': 'cookie-1'},
                    query_params={'project': 'proj-123'},
                )
            )
            self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-1'})
            self.assertEqual(state['active_project_id'], 'proj-123')
            bad_state = {}
            bridge.sync_browser_session(
                bad_state,
                renderer,
                cookies={'scenesound_session': 'cookie-1'},
                query_params={'project': 'bad/path'},
            )
            self.assertNotIn('active_project_id', bad_state)
        renderer.assert_not_called()

    def test_require_httponly_cookie_disables_session_storage_bridge(self):
        state = {}
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should be disabled'))
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            self.assertTrue(bridge.sync_browser_session(state, renderer, cookies={}))
            self.assertNotIn('firebase_session', state)
            bridge.queue_save(state, session(), 'p')
            self.assertNotIn('_auth_bridge_command', state)
        renderer.assert_not_called()

    def test_httponly_cookie_reload_restores_project_from_query_params(self):
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should not run'))
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            state = {}
            self.assertTrue(
                bridge.sync_browser_session(
                    state,
                    renderer,
                    cookies={'scenesound_session': 'cookie-1'},
                    query_params={'project': 'proj-123'},
                )
            )
            self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-1'})
            self.assertEqual(state['active_project_id'], 'proj-123')
            bad_state = {}
            bridge.sync_browser_session(
                bad_state,
                renderer,
                cookies={'scenesound_session': 'cookie-1'},
                query_params={'project': 'bad/path'},
            )
            self.assertNotIn('active_project_id', bad_state)
        renderer.assert_not_called()

    def test_logout_clear_prevents_immediate_cookie_rehydration(self):
        state = {}
        bridge.queue_clear(state)
        self.assertTrue(bridge.sync_browser_session(state, acknowledge, cookies={'scenesound_session': 'stale-cookie'}))
        self.assertNotIn('firebase_session', state)
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            state2 = {}
            bridge.queue_clear(state2)
            self.assertTrue(bridge.sync_browser_session(state2, cookies={'scenesound_session': 'stale-cookie'}))
            self.assertNotIn('firebase_session', state2)

    def test_httponly_cookie_reload_syncs_cookie_changes_without_session_storage(self):
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should not run'))
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            state = {}
            self.assertTrue(bridge.sync_browser_session(state, renderer, cookies={'scenesound_session': 'cookie-1'}))
            self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-1'})
            self.assertTrue(bridge.sync_browser_session(state, renderer, cookies={'scenesound_session': 'cookie-2'}))
            self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-2'})
        renderer.assert_not_called()

    def test_httponly_cookie_reload_restores_project_from_query_params(self):
        renderer = Mock(side_effect=AssertionError('sessionStorage bridge should not run'))
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            state = {}
            self.assertTrue(
                bridge.sync_browser_session(
                    state,
                    renderer,
                    cookies={'scenesound_session': 'cookie-1'},
                    query_params={'project': 'proj-123'},
                )
            )
            self.assertEqual(state['firebase_session'], {'session_cookie': 'cookie-1'})
            self.assertEqual(state['active_project_id'], 'proj-123')
            bad_state = {}
            bridge.sync_browser_session(
                bad_state,
                renderer,
                cookies={'scenesound_session': 'cookie-1'},
                query_params={'project': 'bad/path'},
            )
            self.assertNotIn('active_project_id', bad_state)
        renderer.assert_not_called()


class Navigate(BaseException):
    pass


class Rerun(BaseException):
    pass


class Stopped(BaseException):
    pass


class Sidebar:
    def __init__(self, ui): self.ui = ui
    def __enter__(self): self.ui.in_sidebar = True; return self.ui
    def __exit__(self, *args): self.ui.in_sidebar = False


class UI(KeyUI):
    def __init__(self):
        super().__init__()
        self.in_sidebar = False
        self.sidebar = Sidebar(self)
        self.locations = []
        self.values = {}
        self.page_link = Mock()
        self.visited = None
    def button(self, label, **kw):
        self.register(kw)
        self.locations.append((label, self.in_sidebar))
        if label in self.clicks:
            self.clicks.remove(label); return True
        return False
    def form(self, label, **kw):
        self.locations.append((label, self.in_sidebar)); return self
    def text_input(self, label, *args, **kw):
        self.register(kw)
        return self.values.get(kw.get('key'), self.values.get(label, kw.get('value', '')))
    def radio(self, *args, **kw): return self.values.get(kw.get('key'), 'Sign in')
    def rerun(self): raise Rerun()
    def stop(self): raise Stopped()
    def switch_page(self, page): self.visited = page; raise Navigate()


class EmailNotVerifiedError(RuntimeError):
    def __init__(self, message, *, email='', id_token=None):
        super().__init__(message)
        self.email = email
        self.id_token = id_token


def account(ui):
    backend = SimpleNamespace(BackendError=RuntimeError, EmailNotVerifiedError=EmailNotVerifiedError)
    for name in ('create_project', 'get_profile', 'get_project', 'list_projects', 'require_user',
                 'sign_in', 'sign_up', 'sign_out', 'send_verification_email', 'is_email_verified'):
        setattr(backend, name, Mock())
    backend.require_user.return_value = {'uid': 'A', 'email': 'person@example.test', 'email_verified': True}
    backend.get_profile.return_value = {'role': 'client', 'display_name': 'Demo'}
    backend.list_projects.return_value = [{'id': 'p', 'title': 'Scene'}]
    backend.get_project.side_effect = lambda user, pid: {'id': pid, 'title': 'Scene'}
    deps = {'streamlit': ui, 'firebase_backend': backend,
            'browser_session': bridge, 'project_tools_ui': SimpleNamespace(show_restore_tools=Mock()),
            'project_state': SimpleNamespace(sync=Mock())}
    module = load('home_auth_under_test', 'firebase_ui.py', deps)
    return module, backend, deps


class HomeAccountTests(TestCase):
    def setup_ui(self, authenticated=True):
        ui = UI()
        ui.session_state = {'_auth_bridge_ready': True}
        if authenticated:
            ui.session_state.update(firebase_session=session(), firebase_user_id='A')
        return ui

    def test_signed_out_home_shows_login_on_main_page_without_private_reads(self):
        ui = self.setup_ui(False)
        auth, backend, deps = account(ui)
        with patch.dict(sys.modules, deps): auth.show_home_workspace({'scene': 'step-one'})
        self.assertIn(('account_login', False), ui.locations)
        backend.require_user.assert_not_called()
        backend.list_projects.assert_not_called()

    def test_signed_in_home_shows_open_and_create_on_main_page(self):
        ui = self.setup_ui()
        auth, backend, deps = account(ui)
        with patch.dict(sys.modules, deps): auth.show_home_workspace({'scene': 'step-one'})
        self.assertIn(('Open project →', False), ui.locations)
        self.assertIn(('home_create_project', False), ui.locations)
        self.assertIn(('Create project →', False), ui.locations)
        backend.require_user.assert_called_once()

    def test_new_account_with_no_projects_still_sees_create_form(self):
        ui = self.setup_ui()
        auth, backend, deps = account(ui)
        backend.list_projects.return_value = []
        with patch.dict(sys.modules, deps): auth.show_home_workspace({'scene': 'step-one'})
        self.assertIn(('home_create_project', False), ui.locations)
        backend.get_project.assert_not_called()

    def test_restored_browser_token_is_server_verified_before_project_list(self):
        ui = self.setup_ui(False)
        bridge.sync_browser_session(ui.session_state, lambda command: acknowledge(command, record={'schema': 1, 'session': session()}))
        auth, backend, deps = account(ui)
        backend.require_user.side_effect = RuntimeError('invalid token')
        with patch.dict(sys.modules, deps): auth.show_home_workspace({'scene': 'step-one'})
        backend.list_projects.assert_not_called()
        backend.get_profile.assert_not_called()

    def test_project_open_keeps_login_and_routes_to_step_one(self):
        ui = self.setup_ui()
        ui.clicks.add('Open project →')
        auth, backend, deps = account(ui)
        with patch.dict(sys.modules, deps), self.assertRaises(Navigate):
            auth.show_home_workspace({'scene': 'step-one'})
        self.assertEqual(ui.visited, 'step-one')
        self.assertEqual(ui.session_state['active_project_id'], 'p')
        self.assertEqual(ui.session_state['_auth_bridge_command']['action'], 'write')
        backend.get_project.assert_called()

    def test_create_opens_the_created_project_and_routes_to_step_one(self):
        ui = self.setup_ui()
        ui.values['Project name'] = 'New scene'
        ui.clicks.add('Create project →')
        auth, backend, deps = account(ui)
        backend.create_project.return_value = 'new'
        with patch.dict(sys.modules, deps), self.assertRaises(Navigate):
            auth.show_home_workspace({'scene': 'step-one'})
        backend.create_project.assert_called_once()
        self.assertEqual(backend.create_project.call_args.args[1], 'New scene')
        self.assertEqual(ui.session_state['active_project_id'], 'new')
        self.assertEqual(ui.visited, 'step-one')

    def test_signin_clears_old_media_and_queues_browser_write(self):
        ui = self.setup_ui(False)
        ui.session_state['audio_result'] = b'old-private-media'
        ui.values.update(account_email='person@example.test', account_password='example-password')
        ui.clicks.add('Sign in')
        auth, backend, deps = account(ui)
        backend.sign_in.return_value = session()
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth._login_form(ui)
        self.assertNotIn('audio_result', ui.session_state)
        self.assertEqual(ui.session_state['_auth_bridge_command']['action'], 'write')

    def test_logout_revokes_server_session_clears_media_and_queues_browser_clear(self):
        ui = self.setup_ui()
        ui.session_state['audio_result'] = b'private'
        auth, backend, deps = account(ui)
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun): auth._log_out()
        backend.sign_out.assert_called_once()
        self.assertNotIn('firebase_session', ui.session_state)
        self.assertNotIn('audio_result', ui.session_state)
        self.assertEqual(ui.session_state['_auth_bridge_command']['action'], 'clear')

    def test_cookie_mode_logout_invokes_http_logout_and_stops(self):
        ui = self.setup_ui()
        ui.session_state.update(firebase_session={'session_cookie': 'cookie-abc'}, _auth_bridge_cookie_mode=True)
        html_mock = Mock()
        deps_components = SimpleNamespace(v1=SimpleNamespace(html=html_mock))
        ui.components = deps_components
        auth, backend, deps = account(ui)
        deps['streamlit.components'] = deps_components
        deps['streamlit.components.v1'] = deps_components.v1
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}), \
             patch.dict(sys.modules, deps), \
             self.assertRaises(Stopped):
            auth._log_out()
        backend.sign_out.assert_called_once_with({'session_cookie': 'cookie-abc'})
        self.assertNotIn('firebase_session', ui.session_state)
        html_mock.assert_called_once()
        self.assertIn('/auth/logout', html_mock.call_args.args[0])

    def test_signup_stores_pending_verification_without_opening_session(self):
        ui = self.setup_ui(False)
        ui.values.update(account_mode='Create account', account_email='new@example.test', account_password='example-password')
        ui.values['Confirm password'] = 'example-password'
        ui.clicks.add('Create account')
        auth, backend, deps = account(ui)
        backend.sign_up.return_value = {
            'verification_required': True,
            'email': 'new@example.test',
            'verification_sent': True,
            'id_token': 'unverified-tok',
        }
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth._login_form(ui)
        self.assertNotIn('firebase_session', ui.session_state)
        self.assertEqual(ui.session_state['_pending_verification']['email'], 'new@example.test')
        self.assertEqual(ui.session_state['_auth_bridge_command']['action'], 'clear')
        self.assertEqual(ui.session_state['account_mode'], 'Sign in')

    def test_unverified_signin_shows_verification_panel_without_session(self):
        ui = self.setup_ui(False)
        ui.values.update(account_email='new@example.test', account_password='example-password')
        ui.clicks.add('Sign in')
        auth, backend, deps = account(ui)
        backend.sign_in.side_effect = EmailNotVerifiedError(
            'Verify your email first.', email='new@example.test', id_token='unverified-tok',
        )
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth._login_form(ui)
        self.assertNotIn('firebase_session', ui.session_state)
        self.assertEqual(ui.session_state['_pending_verification']['email'], 'new@example.test')
        self.assertIn('Verify your email first.', ui.session_state['account_login_error'])

    def test_verification_panel_resend_and_check_flow(self):
        ui = self.setup_ui(False)
        ui.session_state['_pending_verification'] = {'email': 'new@example.test', 'id_token': 'tok', 'sent': False}
        ui.clicks.add('Resend verification email')
        auth, backend, deps = account(ui)
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth._login_form(ui)
        backend.send_verification_email.assert_called_once_with('tok')
        self.assertTrue(ui.session_state['_pending_verification']['sent'])

        ui2 = self.setup_ui(False)
        ui2.session_state['_pending_verification'] = {'email': 'new@example.test', 'id_token': 'tok', 'sent': True}
        ui2.clicks.add("I've verified my email")
        auth2, backend2, deps2 = account(ui2)
        backend2.is_email_verified.return_value = True
        with patch.dict(sys.modules, deps2), self.assertRaises(Rerun):
            auth2._login_form(ui2)
        backend2.is_email_verified.assert_called_once_with('tok')
        self.assertNotIn('_pending_verification', ui2.session_state)
        self.assertEqual(ui2.session_state['_pending_account_mode'], 'Sign in')

    def test_unverified_restored_session_is_cleared(self):
        ui = self.setup_ui(True)
        auth, backend, deps = account(ui)
        backend.require_user.side_effect = EmailNotVerifiedError('Verify email.', email='a@example.test')
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth._verified_account()
        self.assertNotIn('firebase_session', ui.session_state)
        self.assertEqual(ui.session_state['_auth_bridge_command']['action'], 'clear')

    def test_cookie_mode_reload_on_studio_page_recovers_query_project_and_redirects_if_missing(self):
        ui = self.setup_ui(False)
        ui.query_params = {'project': 'proj-42'}
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}):
            with patch.dict(sys.modules, {'streamlit': ui}):
                self.assertTrue(bridge.sync_browser_session(ui.session_state, cookies={'scenesound_session': 'cookie-1'}))
        self.assertEqual(ui.session_state['active_project_id'], 'proj-42')

        auth, backend, deps = account(ui)
        with patch.dict(os.environ, {'SCENESOUND_REQUIRE_HTTPONLY_COOKIE': '1'}), \
             patch.dict(sys.modules, deps):
            project = auth.require_workspace(home_page='home-page')
        self.assertEqual(project['id'], 'proj-42')
        self.assertEqual(ui.query_params.get('project'), 'proj-42')
        backend.get_project.assert_called_once_with({'session_cookie': 'cookie-1'}, 'proj-42')

        # Missing both session project and query param routes back to Home instead of stalling.
        ui2 = self.setup_ui(True)
        ui2.query_params = {}
        auth2, _, deps2 = account(ui2)
        with patch.dict(sys.modules, deps2), self.assertRaises(Navigate):
            auth2.require_workspace(home_page='home-page')
        self.assertEqual(ui2.visited, 'home-page')

    def test_profile_display_name_update_and_password_reset_controls(self):
        ui = self.setup_ui(True)
        ui.session_state['active_project_id'] = 'p'
        ui.values['profile_display_name_input'] = 'Selina H'
        ui.clicks.add('Save name')
        auth, backend, deps = account(ui)
        backend.update_display_name = Mock()
        with patch.dict(sys.modules, deps), self.assertRaises(Rerun):
            auth.require_workspace(home_page='home-page')
        backend.update_display_name.assert_called_once_with(ui.session_state['firebase_session'], 'Selina H')

        ui_login = self.setup_ui(False)
        ui_login.values['account_reset_email'] = 'user@example.test'
        ui_login.clicks.add('Send reset link')
        auth_login, backend_login, deps_login = account(ui_login)
        backend_login.send_password_reset_email = Mock(return_value='Reset link sent.')
        with patch.dict(sys.modules, deps_login), self.assertRaises(Rerun):
            auth_login._login_form(ui_login)
        backend_login.send_password_reset_email.assert_called_once_with('user@example.test')
        self.assertEqual(ui_login.session_state['account_notice'], 'Reset link sent.')

    def test_upload_and_page_rate_limiting_and_auth_gateway_reset(self):
        import asyncio
        import auth_gateway
        import cloud_storage
        import rate_limits

        rate_limits.upload_limiter.reset()
        rate_limits.page_limiter.reset()
        self.addCleanup(rate_limits.upload_limiter.reset)
        self.addCleanup(rate_limits.page_limiter.reset)

        # Upload rate limit: 10 uploads/min per user in cloud_storage._save, isolated per owner.
        with patch.object(cloud_storage, '_context', side_effect=lambda sess, pid: (sess['uid'], 'app', 'db')), \
             patch.object(cloud_storage, '_save_for_owner', return_value='media-id'):
            for _ in range(rate_limits.UPLOAD_LIMIT_PER_MINUTE):
                self.assertEqual(
                    cloud_storage.save_audio({'uid': 'u1'}, 'p1', b'data', 'a.mp3'),
                    'media-id',
                )
            with self.assertRaisesRegex(cloud_storage.CloudStorageError, 'upload limit'):
                cloud_storage.save_audio({'uid': 'u1'}, 'p1', b'data', 'a.mp3')
            # Another user is unaffected.
            self.assertEqual(
                cloud_storage.save_audio({'uid': 'u2'}, 'p2', b'data', 'a.mp3'),
                'media-id',
            )

        # Page-request rate limit: sliding window resets after 60s and throttles auth_gateway middleware.
        t0 = 1000.0
        for i in range(rate_limits.PAGE_LIMIT_PER_MINUTE):
            rate_limits.check_page_rate_limit('ip:203.0.113.5', now=t0 + i * 0.1)
        with self.assertRaises(rate_limits.RateLimitExceeded):
            rate_limits.check_page_rate_limit('ip:203.0.113.5', now=t0 + 20.0)
        # After 60 seconds, the window recovers.
        rate_limits.check_page_rate_limit('ip:203.0.113.5', now=t0 + 61.0)

        # Auth gateway reset endpoint + 429 response.
        with patch.object(auth_gateway, 'send_password_reset_email', return_value='Reset email sent.') as reset_mock:
            res = auth_gateway.reset_password('person@example.test')
            self.assertEqual(res.status_code, 200)
            self.assertIn('Reset email sent.', res.body.decode())
            reset_mock.assert_called_once_with('person@example.test')

        req = SimpleNamespace(
            url=SimpleNamespace(path='/auth/login'),
            headers={'accept': 'application/json', 'x-forwarded-for': '198.51.100.7'},
            client=SimpleNamespace(host='127.0.0.1'),
        )
        for _ in range(rate_limits.PAGE_LIMIT_PER_MINUTE):
            rate_limits.check_page_rate_limit('198.51.100.7')
        async def _unused(_r):
            raise AssertionError('should be rate limited')
        throttled = asyncio.run(auth_gateway._rate_limit_requests(req, _unused))
        self.assertEqual(throttled.status_code, 429)


class PromptFlowTests(TestCase):
    def scene(self, has_prompt=False):
        ui = UI()
        inputs(ui.session_state, 'project')
        if has_prompt: set_prompt(ui.session_state, 'project', 'Old instructions')
        ui.clicks.add('Update prompt' if has_prompt else 'Create prompt')
        deps = app_dependencies(ui)
        deps['streamlit'] = ui
        module = load('scene_flow_test', 'studio_pages/scene.py', deps)
        with patch.dict(sys.modules, deps), self.assertRaises(Navigate):
            module.render({'id': 'project'}, ROOT, {'generate': 'step-two'})
        return ui, deps

    def test_create_opens_step_two_without_submitting_generation(self):
        ui, deps = self.scene()
        self.assertEqual(ui.visited, 'step-two')
        self.assertTrue(inputs(ui.session_state, 'project')['prompt'])
        deps['generation_ui'].generation_controls.assert_not_called()
        self.assertNotIn('project_studio_prompt_editor', ui.callbacks)

    def test_update_opens_step_two_and_replaces_previous_prompt(self):
        ui, _ = self.scene(True)
        self.assertEqual(ui.visited, 'step-two')
        self.assertNotEqual(inputs(ui.session_state, 'project')['prompt'], 'Old instructions')

    def test_revision_editor_opens_step_two(self):
        ui = UI()
        module = load('revision_flow_test', 'studio_pages/revisions.py', {'streamlit': ui})
        with self.assertRaises(Navigate):
            module._open_prompt_editor({'id': 'project'}, {'generate': 'step-two'}, 'Review the revision')
        self.assertEqual(ui.visited, 'step-two')

    def test_step_two_editor_callback_updates_prompt_passed_to_generation_controls(self):
        ui = UI()
        set_prompt(ui.session_state, 'project', 'Quiet piano, no vocals')
        deps = app_dependencies(ui)
        deps['streamlit'] = ui
        deps['studio_pages.revisions'] = SimpleNamespace(**{name: Mock(return_value=[]) for name in
            ('history', 'remember_version', 'complete_revision', 'begin_prompt_edit', 'saved_history_controls', 'render')})
        module = load('generate_flow_test', 'studio_pages/generate.py', deps)
        with patch.dict(sys.modules, deps):
            module.render({'id': 'project'}, ROOT, {'scene': 'step-one', 'preview': 'preview', 'compare': 'compare'})
            ui.session_state['project_generate_prompt'] = 'Gentle strings, no vocals'
            ui.callbacks['project_generate_prompt'][0]()
            # A new Streamlit run has a fresh widget registry.
            ui.keys.clear()
            module.render({'id': 'project'}, ROOT, {'scene': 'step-one', 'preview': 'preview', 'compare': 'compare'})
        self.assertEqual(deps['generation_ui'].generation_controls.call_args.args[1], 'Gentle strings, no vocals')

if __name__ == '__main__': main()
