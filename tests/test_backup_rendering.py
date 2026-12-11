"""Render real account/backup UI with a boundary that rejects duplicate keys."""
import importlib.util
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from test_studio_pages import FakeStreamlit, app_dependencies, routing_modules

ROOT = Path(__file__).resolve().parents[1]

class Stopped(BaseException):
    pass

class DuplicateKey(RuntimeError):
    pass

class UI(FakeStreamlit):
    def __init__(self):
        super().__init__()
        self.keys = set()
        self.backup_panels = 0
    def register(self, kwargs):
        key = kwargs.get('key')
        if key is not None:
            if key in self.keys:
                raise DuplicateKey(key)
            self.keys.add(key)
    def button(self, label, **kwargs):
        self.register(kwargs)
        return False
    def checkbox(self, label, **kwargs):
        self.register(kwargs)
        return False
    def file_uploader(self, *args, **kwargs):
        self.register(kwargs)
        return None
    def text_input(self, label, *args, **kwargs):
        self.register(kwargs)
        return kwargs.get('value', '')
    def selectbox(self, label, options, **kwargs):
        self.register(kwargs)
        return options[kwargs.get('index', 0)]
    def expander(self, label, **kwargs):
        if label == 'Backup & restore':
            self.backup_panels += 1
        return self
    def stop(self):
        raise Stopped()


def load(name, filename, dependencies):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, dependencies):
        spec.loader.exec_module(module)
    return module


class BackupRenderingTests(TestCase):
    def prepare(self, *, active=True):
        st = UI()
        st.session_state.update(firebase_session='offline-session', firebase_user_id='A')
        if active:
            st.session_state.update(active_project_id='project', _workspace_loaded='project')
        backend = SimpleNamespace(BackendError=RuntimeError)
        for name in ('create_project', 'get_profile', 'get_project', 'list_projects',
                     'require_user', 'sign_in', 'sign_up', 'sign_out', 'update_display_name'):
            setattr(backend, name, Mock())
        backend.require_user.return_value = {'uid': 'A'}
        backend.get_profile.return_value = {'role': 'client', 'display_name': 'Test'}
        backend.get_project.return_value = {'id': 'project', 'title': 'Demo'}
        backend.list_projects.return_value = [{'id': 'project', 'title': 'Demo'}] if active else []
        deps = app_dependencies(st)
        deps['firebase_backend'] = backend
        backups = SimpleNamespace(export_project=Mock(), restore_project=Mock())
        deps['project_backup'] = backups
        deps['project_state'].capture = Mock(return_value={})
        tools = load('backup_tools_test', 'project_tools_ui.py', deps)
        deps['project_tools_ui'] = tools
        auth = load('backup_auth_test', 'firebase_ui.py', deps)
        deps['firebase_ui'] = auth
        return st, deps, backups

    def test_private_pages_do_not_mount_removed_backup_ui(self):
        for route in ('scene', 'generate', 'preview', 'edit', 'compare'):
            with self.subTest(route=route):
                st, deps, backups = self.prepare()
                st.route = route
                with routing_modules(deps):
                    runpy.run_path(str(ROOT / 'app.py'))
                self.assertEqual(st.backup_panels, 0)
                self.assertNotIn('restore_project_zip', st.keys)
                backups.export_project.assert_not_called()
                backups.restore_project.assert_not_called()

    def test_no_backup_import_before_creating_a_project(self):
        st, deps, backups = self.prepare(active=False)
        st.route = 'scene'
        with patch.dict(sys.modules, deps):
            with self.assertRaises(Stopped):
                runpy.run_path(str(ROOT / 'app.py'))
        self.assertEqual(st.backup_panels, 0)
        self.assertNotIn('restore_project_zip', st.keys)
        backups.restore_project.assert_not_called()
        deps['project_state'].initialize.assert_not_called()

    def test_signed_out_home_does_not_render_private_backup_controls(self):
        st, deps, _ = self.prepare()
        st.route = 'home'
        st.session_state.pop('firebase_session', None)
        with patch.dict(sys.modules, deps):
            runpy.run_path(str(ROOT / 'app.py'))
        self.assertEqual(st.backup_panels, 0)
        self.assertNotIn('restore_project_zip', st.keys)

    def test_legacy_backup_renderer_remains_separate_and_boundary_detects_duplicate_calls(self):
        st, deps, _ = self.prepare()
        with patch.dict(sys.modules, deps):
            deps['project_tools_ui'].show_restore_tools(st.session_state['firebase_session'])
            with self.assertRaises(DuplicateKey):
                deps['project_tools_ui'].show_restore_tools(st.session_state['firebase_session'])
        self.assertEqual(st.backup_panels, 2)

if __name__ == '__main__':
    main()
