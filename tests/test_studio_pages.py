"""Offline routing/state/editor-boundary checks; no Streamlit SDK or API calls."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace, ModuleType
from unittest import TestCase, main
from unittest.mock import Mock, patch
import base64
import importlib.util
import io
import runpy
import sys
import wave

from studio_state import inputs, change_field, set_prompt, set_video, clear_video, signature
import browser_session

ROOT = Path(__file__).resolve().parents[1]


class InputTests(TestCase):
    def test_page_widget_cleanup_preserves_prompt_footage_and_scene(self):
        session = {}
        model = inputs(session, 'project')
        change_field(session, 'project', 'mood', 'Calm')
        set_prompt(session, 'project', 'Quiet piano, no vocals')
        set_video(session, 'project', b'footage', 'scene.mp4')
        session['_studio_scene'] = 'temporary widget'
        del session['_studio_scene']
        restored = inputs(session, 'project')
        self.assertIs(restored, model)
        self.assertEqual((restored['mood'], restored['prompt'], restored['video']),
                         ('Calm', 'Quiet piano, no vocals', b'footage'))

    def test_input_change_invalidates_draft_but_keeps_completed_audio(self):
        session = {'audio_result': {'data': b'completed'}}
        set_prompt(session, 'project', 'old prompt')
        session['matches'] = [{'id': 'old'}]
        change_field(session, 'project', 'scene', 'New scene')
        self.assertIsNone(inputs(session, 'project')['prompt'])
        self.assertNotIn('matches', session)
        self.assertNotIn('prompt_draft', session)
        self.assertEqual(session['audio_result']['data'], b'completed')

    def test_same_input_does_not_erase_reviewed_prompt(self):
        session = {}
        model = inputs(session, 'project')
        set_prompt(session, 'project', 'reviewed')
        change_field(session, 'project', 'mood', model['mood'])
        self.assertEqual(model['prompt'], 'reviewed')

    def test_project_model_does_not_carry_footage_or_prompt_to_other_project(self):
        session = {}
        set_video(session, 'one', b'private', 'private.mp4')
        set_prompt(session, 'one', 'private request')
        # Even a model switch without the normal firebase_ui cleanup must not
        # copy a previous project's legacy prompt alias into the new inputs.
        other = inputs(session, 'two')
        self.assertIsNone(other['video'])
        self.assertIsNone(other['prompt'])
        self.assertEqual(other['project_id'], 'two')

    def test_removing_video_keeps_audio_prompt_and_changes_uploader_key(self):
        session = {}
        set_prompt(session, 'project', 'keep prompt')
        set_video(session, 'project', b'footage', 'clip.mp4')
        clear_video(session, 'project')
        model = inputs(session, 'project')
        self.assertEqual((model['video'], model['prompt'], model['upload_revision']), (None, 'keep prompt', 1))


class FakeStreamlit(ModuleType):
    """UI boundary substitute, not a browser or real Streamlit runtime."""
    def __init__(self):
        super().__init__('streamlit')
        self.session_state = {'firebase_session': 'offline-session'}
        self.route = 'scene'
        self.sidebar = self
        self.callbacks = {}
        self.containers = []
        self.clicks = set()
        self.html_values = []
        self.switched_pages = []
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def __getattr__(self, name): return lambda *a, **k: None
    def empty(self): return self
    def container(self, *args, **kwargs):
        self.containers.append(kwargs.get('key')); return self
    def expander(self, *args, **kwargs): return self
    def form(self, *args, **kwargs): return self
    def spinner(self, *args, **kwargs): return self
    def text_input(self, label, *args, **kwargs): return self.session_state.get(kwargs.get('key'), kwargs.get('value', ''))
    def form_submit_button(self, label, **kwargs): return self.button(label, **kwargs)
    def html(self, body, **kwargs): self.html_values.append(str(body))
    def columns(self, columns, **kwargs): return [self] * (columns if isinstance(columns, int) else len(columns))
    def Page(self, callback, **kwargs): return SimpleNamespace(run=callback, **kwargs)
    def navigation(self, pages, **kwargs):
        self.pages = [p for group in pages.values() for p in group] if isinstance(pages, dict) else pages
        return next(p for p in self.pages if p.url_path == self.route)
    def text_area(self, label, *args, key=None, **kwargs):
        self.callbacks[key] = (kwargs.get('on_change'), kwargs.get('args', ()))
        return self.session_state.get(key, kwargs.get('value', ''))
    def selectbox(self, label, options, **kwargs):
        self.callbacks[kwargs.get('key')] = (kwargs.get('on_change'), kwargs.get('args', ()))
        return self.session_state.get(kwargs.get('key'), options[0])
    def slider(self, *args, **kwargs): return self.session_state.get(kwargs.get('key'), args[3] if len(args) > 3 else 10)
    def file_uploader(self, *args, **kwargs): return None
    def button(self, label, **kwargs):
        if label in self.clicks:
            self.clicks.remove(label); return True
        return False
    def switch_page(self, page): self.switched_pages.append(page)
    def page_link(self, page, **kwargs):
        if page not in self.pages: raise AssertionError('unregistered page')


def app_dependencies(st):
    return {
        'streamlit': st,
        'comparison_ui': SimpleNamespace(remember_completed=Mock(), show_comparison=Mock()),
        'editing_workspace': SimpleNamespace(show_sound_workspace=Mock()),
        'firebase_ui': SimpleNamespace(require_workspace=Mock(return_value={'id': 'project', 'title': 'Demo'}), _log_out=Mock(), show_home_workspace=Mock()),
        'browser_session': SimpleNamespace(sync_browser_session=Mock(side_effect=lambda state: (state.update(_auth_bridge_ready=True) or True)), bridge_state=browser_session.bridge_state, queue_save=browser_session.queue_save, queue_clear=browser_session.queue_clear, ready=browser_session.ready),
        'firebase_backend': SimpleNamespace(BackendError=RuntimeError),
        'project_state': SimpleNamespace(initialize=Mock(), sync=Mock()),
        'project_tools_ui': SimpleNamespace(show_project_tools=Mock(), show_restore_tools=Mock()),
        'media_ui': SimpleNamespace(show_saved_media=Mock(), save_audio_button=Mock()),
        'media_upload': SimpleNamespace(upload_files=Mock(return_value=[]), MIME={}),
        'generation_ui': SimpleNamespace(generation_controls=Mock()),
        'mvp.nlp': SimpleNamespace(load_sound_descriptions=Mock(return_value=[]), retrieve_examples=Mock(return_value=[])),
        'mvp.mood': SimpleNamespace(suggest_mood_from_scene=Mock(return_value={'preset':'Calm','direction':'Quiet scene'})),
        'video_preview_ui': SimpleNamespace(inspect_uploaded_video=Mock(return_value=None), show_video_preview=Mock()),
    }


@contextmanager
def routing_modules(dependencies):
    # Each renderer imports the current fake Streamlit at module load time.
    # Unittest discovery may already have imported the package before this test.
    with patch.dict(sys.modules, dependencies):
        for name in tuple(sys.modules):
            if name == 'studio_pages' or name.startswith('studio_pages.'):
                del sys.modules[name]
        yield


class RoutingTests(TestCase):
    def test_navigation_does_not_assign_button_or_upload_widget_values(self):
        class GuardedState(dict):
            def __setitem__(self, key, value):
                if key in ('comparison_demo', 'comparison_load_library', 'comparison_download', 'comparison_uploads'):
                    raise AssertionError('Button/file widget state cannot be assigned')
                super().__setitem__(key, value)
        st = FakeStreamlit()
        st.session_state = GuardedState({**st.session_state, 'comparison_demo': False,
                                        'comparison_uploads': [], 'comparison_length_clip': 10})
        with routing_modules(app_dependencies(st)):
            runpy.run_path(str(ROOT / 'app.py'))
        self.assertEqual(st.session_state['comparison_length_clip'], 10)

    def test_main_flow_and_optional_pages_only_run_their_active_content(self):
        st = FakeStreamlit()
        deps = app_dependencies(st)
        with routing_modules(deps):
            for route in ('home', 'scene', 'generate', 'preview', 'edit', 'compare'):
                st.route = route
                runpy.run_path(str(ROOT / 'app.py'))
                if route == 'home':
                    deps['firebase_ui'].require_workspace.assert_not_called()
                    deps['editing_workspace'].show_sound_workspace.assert_not_called()
                else:
                    call = deps['editing_workspace'].show_sound_workspace.call_args
                    self.assertEqual(call.kwargs['active'], route == 'edit')
                self.assertEqual([p.url_path for p in st.pages], ['home', 'scene', 'generate', 'preview', 'edit', 'compare'])
        self.assertEqual(deps['generation_ui'].generation_controls.call_count, 1)
        self.assertEqual(deps['comparison_ui'].show_comparison.call_count, 1)
        self.assertEqual(deps['editing_workspace'].show_sound_workspace.call_count, 5)
        self.assertEqual(deps['firebase_ui'].require_workspace.call_count, 5)

    def test_reviewed_prompt_and_upload_reach_generate_edit_and_compare(self):
        st = FakeStreamlit()
        model = inputs(st.session_state, 'project')
        set_video(st.session_state, 'project', b'footage', 'my-scene.mp4')
        set_prompt(st.session_state, 'project', 'Reviewed piano prompt')
        deps = app_dependencies(st)
        with routing_modules(deps):
            for route in ('generate', 'edit', 'compare', 'scene'):
                st.route = route
                runpy.run_path(str(ROOT / 'app.py'))
        self.assertEqual(deps['generation_ui'].generation_controls.call_args.args[1], 'Reviewed piano prompt')
        self.assertEqual(deps['comparison_ui'].show_comparison.call_args.args[1], b'footage')
        self.assertEqual(deps['editing_workspace'].show_sound_workspace.call_args.kwargs['video_name'], 'my-scene.mp4')
        self.assertEqual(model['prompt'], 'Reviewed piano prompt')

    def test_scene_form_applies_settings_and_opens_step_two_only_on_submit(self):
        st = FakeStreamlit()
        deps = app_dependencies(st)
        with routing_modules(deps):
            runpy.run_path(str(ROOT / 'app.py'))
            st.session_state['project_brief_scene'] = 'Forest in morning mist'
            st.session_state['project_brief_duration'] = 20
            runpy.run_path(str(ROOT / 'app.py'))
            self.assertEqual(inputs(st.session_state, 'project')['duration'], 10)
            st.clicks.add('Create prompt')
            runpy.run_path(str(ROOT / 'app.py'))
            self.assertEqual(inputs(st.session_state, 'project')['duration'], 20)
            self.assertEqual(st.switched_pages[-1].url_path, 'generate')
            self.assertNotIn('project_studio_prompt_editor', st.callbacks)
            st.route = 'generate'
            runpy.run_path(str(ROOT / 'app.py'))
        self.assertEqual(signature(inputs(st.session_state, 'project'))[0], 'Forest in morning mist')

    def test_failed_authorization_prevents_all_private_page_rendering(self):
        st = FakeStreamlit()
        deps = app_dependencies(st)
        deps['firebase_ui'].require_workspace.side_effect = PermissionError('signed out')
        with routing_modules(deps), self.assertRaises(PermissionError):
            runpy.run_path(str(ROOT / 'app.py'))
        deps['editing_workspace'].show_sound_workspace.assert_not_called()
        deps['generation_ui'].generation_controls.assert_not_called()
        deps['comparison_ui'].show_comparison.assert_not_called()


def load_editor(st, save, remember):
    component = ModuleType('streamlit.components')
    component_v1 = ModuleType('streamlit.components.v1')
    component_v1.declare_component = Mock(return_value=Mock())
    deps = {'streamlit': st, 'streamlit.components': component, 'streamlit.components.v1': component_v1,
            'cloud_storage': SimpleNamespace(CloudStorageError=RuntimeError, save_audio=save),
            'firebase_backend': SimpleNamespace(BackendError=RuntimeError),
            'comparison_ui': SimpleNamespace(remember_completed=remember)}
    spec = importlib.util.spec_from_file_location('editor_page_offline', ROOT / 'editing_workspace/__init__.py')
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, deps): spec.loader.exec_module(module)
    return module


def event():
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((2, 2, 44100, 0, 'NONE', 'not compressed'))
        wav.writeframes(bytes(44100 * 4))
    return {'action': 'compare', 'wav': base64.b64encode(output.getvalue()).decode(),
            'version': 'browser-mix-1', 'name': 'Piano edit', 'mood': 'Calm', 'parent': 'previous-take'}


class EditorBoundaryTests(TestCase):
    def test_comparison_mix_has_no_forged_saved_media_id(self):
        st, save, remember = FakeStreamlit(), Mock(), Mock()
        editor = load_editor(st, save, remember)
        editor._handle_edit(event(), {'id': 'project'}, None, None, cloud=False)
        result = remember.call_args.args[1]
        self.assertNotIn('id', result)
        self.assertEqual(result['edit_id'], 'browser-mix-1')
        self.assertEqual(st.session_state['edited_audio_versions'][0]['data'], result['data'])
        save.assert_not_called()

    def test_private_editor_save_keeps_name_mood_parent_and_real_media_id(self):
        st, save, remember = FakeStreamlit(), Mock(return_value='a' * 64), Mock()
        editor = load_editor(st, save, remember)
        editor._handle_edit({**event(), 'action': 'save'}, {'id': 'project'}, None, None, cloud=True)
        details = save.call_args.kwargs['metadata']
        self.assertEqual((details['version_name'], details['mood'], details['parent_version_id']),
                         ('Piano edit', 'Calm', 'previous-take'))
        result = remember.call_args.args[1]
        self.assertEqual(result['id'], 'a' * 64)
        self.assertEqual(st.session_state['edited_audio_versions'][0]['id'], 'a' * 64)

    def test_edited_video_export_does_not_double_original_audio(self):
        st, save, remember = FakeStreamlit(), Mock(), Mock()
        editor = load_editor(st, save, remember)
        request = {**event(), 'action': 'export', 'format': 'mp4', 'picture': 'clip'}
        with patch.object(editor, 'create_preview', return_value=b'mp4') as preview:
            result = editor._handle_edit(request, {'id': 'project'}, {'id': 'clip', 'seconds': 1}, b'footage', cloud=False)
        self.assertIs(preview.call_args.kwargs['keep_source_audio'], False)
        self.assertEqual(result['mime'], 'video/mp4')


if __name__ == '__main__':
    main()
