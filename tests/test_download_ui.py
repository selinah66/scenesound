"""Download names change exported copies without changing saved media or formats."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock

from download_ui import download_file, download_filename
from test_studio_pages import FakeStreamlit
from test_backup_rendering import load


class UI(FakeStreamlit):
    def __init__(self):
        super().__init__()
        self.events = []
        self.inputs = []
        self.downloads = []

    def text_input(self, label, **kwargs):
        self.events.append('input')
        self.inputs.append((label, kwargs))
        return super().text_input(label, **kwargs)

    def download_button(self, label, **kwargs):
        self.events.append('download')
        self.downloads.append((label, kwargs))
        return False


class DownloadTests(TestCase):
    def test_name_field_precedes_download_and_enter_uses_edited_name(self):
        ui = UI()
        record = {'data': b'original bytes', 'filename': 'original.mp3', 'version_name': 'Quiet piano'}
        original = deepcopy(record)
        def render():
            download_file(ui, 'Download audio', record['data'], file_name=record['filename'],
                mime='audio/mpeg', key='audio', identity='project', suggested_name=record['version_name'])
        render()
        self.assertEqual(ui.events, ['input', 'download'])
        self.assertEqual(ui.inputs[-1][1]['value'], 'Quiet piano')
        key = ui.inputs[-1][1]['key']
        ui.session_state[key] = 'My film final.mp3'
        render()
        result = ui.downloads[-1][1]
        self.assertEqual(result['file_name'], 'My film final.mp3')
        self.assertEqual(result['data'], b'original bytes')
        self.assertEqual(result['mime'], 'audio/mpeg')
        self.assertEqual(record, original)

    def test_names_keep_real_formats_and_cannot_be_paths(self):
        cases = [
            ('Ending.wav', 'track.mp3', 'Ending.mp3'),
            ('scene.mp4.mp4', 'video.mp4', 'scene.mp4'),
            ('../folder\\movie:final?', 'video.mp4', '_folder_movie_final_.mp4'),
            ('  ', 'track.flac', 'scenesound.flac'),
            ('CON', 'scene.mp4', '_CON.mp4'),
            ('夜景 v2', 'scene.m4a', '夜景 v2.m4a'),
            ('Project.zip', 'backup.zip', 'Project.zip'),
        ]
        for entered, original, expected in cases:
            with self.subTest(entered=entered):
                self.assertEqual(download_filename(entered, original), expected)
        self.assertEqual(len(download_filename('x' * 200, 'audio.wav')), 104)

    def test_fields_are_isolated_by_project_file_and_download_location(self):
        ui = UI()
        def render(key='audio', project='p', data=b'audio'):
            download_file(ui, 'Download', data, file_name='track.wav',
                mime='audio/wav', key=key, identity=project)
            return ui.inputs[-1][1]['key']
        keys = [render(), render(key='sidebar'), render(project='q'), render(data=b'other')]
        self.assertEqual(len(set(keys)), 4)

    def test_editor_download_panel_is_prominent_and_uses_a_renamed_copy(self):
        ui = UI()
        mix = {'data': b'mix', 'filename': 'edit.wav', 'mime': 'audio/wav',
               'project_id': 'p', 'name': 'Saved mix'}
        ui.session_state['edited_audio_versions'] = [mix]
        auto = Mock()
        module = load('download_editor_under_test', 'studio_pages/edit.py', {
            'streamlit': ui, 'media_autosave': SimpleNamespace(autosave_media=auto),
            'audio_playback': SimpleNamespace(play_audio=Mock())})
        module.result_actions({'id': 'p'}, {})
        self.assertIn('edited_download_panel', ui.containers)
        ui.session_state[ui.inputs[-1][1]['key']] = 'Film ending'
        module.result_actions({'id': 'p'}, {})
        download = ui.downloads[-1][1]
        self.assertEqual(download['file_name'], 'Film ending.wav')
        self.assertEqual(download['type'], 'primary')
        self.assertTrue(download['use_container_width'])
        self.assertEqual(mix['name'], 'Saved mix')
        self.assertEqual(mix['filename'], 'edit.wav')

    def test_comparison_audio_and_video_get_independent_names(self):
        import test_media_autosave as fixtures
        from comparison_state import workspace, remember_version, preview_identity
        from hashlib import sha256
        ui, cloud, auto, module = fixtures.ComparisonUITests().prepare()
        state = workspace(ui.session_state, 'p')
        identity = remember_version(state, {'data': b'audio', 'filename': 'track.mp3',
            'mime': 'audio/mpeg', 'name': 'Saved version', 'id': 'saved-a'})
        state.update(clip_id=sha256(b'video').hexdigest(), clip_info={'duration': 10},
            previews={preview_identity(b'video', state['versions'][identity], 10): b'combined'})
        ui.next_favorite = identity
        module.save_choice = Mock(return_value='saved-a')
        module.create_preview = Mock()
        ui.slider = lambda *args, **kwargs: 10
        original = ui.text_input
        def name_input(label, **kwargs):
            if kwargs['key'].startswith('comparison_download_filename_'):
                return 'Audio for film'
            if kwargs['key'].startswith('download_comparison_video_filename_'):
                return 'Final film'
            return original(label, **kwargs)
        ui.text_input = name_input
        ui.download_button = Mock()
        module.show_comparison({'id': 'p'}, b'video', allow_demo=False)
        copies = {call.args[0]: call.kwargs for call in ui.download_button.call_args_list}
        self.assertEqual(copies['Download selected soundtrack']['file_name'], 'Audio for film.mp3')
        self.assertEqual(copies['Download selected video preview']['file_name'], 'Final film.mp4')
        self.assertEqual(state['versions'][identity]['name'], 'Saved version')
        module.create_preview.assert_not_called()


if __name__ == '__main__':
    main()
