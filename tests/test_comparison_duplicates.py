"""Regression checks for open/saved aliases producing duplicate comparison cards."""
from hashlib import sha256
from unittest import TestCase, main
from unittest.mock import Mock

from comparison_state import workspace, remember_version, soundtrack_options, rename_version, preview_identity
import test_media_autosave as fixtures


def recording(**changes):
    return {'data': b'audio', 'filename': 'track.mp3', 'mime': 'audio/mpeg',
            'generation_id': 'generation-1', 'prompt': 'Quiet rain', **changes}


class DuplicateComparisonTests(TestCase):
    def test_current_result_and_saved_metadata_have_one_option(self):
        state = workspace({}, 'p')
        remember_version(state, recording())
        library = {'saved-1': {'id': 'saved-1', 'generation_id': 'generation-1',
            'filename': 'track.mp3', 'sha256': sha256(b'audio').hexdigest()}}
        self.assertEqual(len(soundtrack_options(state, library)), 1)

    def test_legacy_aliases_with_same_saved_id_have_one_option(self):
        state = workspace({}, 'p')
        first = remember_version(state, recording())
        second = remember_version(state, recording(generation_id=None))
        soundtrack_options(state, {})
        state['versions'][first]['id'] = 'saved-1'
        state['versions'][second]['id'] = 'saved-1'
        self.assertEqual(len(soundtrack_options(state, {})), 1)

    def test_distinct_generations_with_identical_bytes_still_compare(self):
        state = workspace({}, 'p')
        remember_version(state, recording())
        remember_version(state, recording(generation_id='generation-2'))
        self.assertEqual(len(soundtrack_options(state, {})), 2)

    def test_distinct_generations_sharing_a_deduplicated_media_id_remain_distinct(self):
        state = workspace({}, 'p')
        remember_version(state, recording(id='same-content-record'))
        remember_version(state, recording(id='same-content-record', generation_id='generation-2'))
        self.assertEqual(len(soundtrack_options(state, {})), 2)

    def test_identical_file_references_render_one_name_widget(self):
        # Metadata from an older saved record can omit provider/edit identifiers.
        # Both selected records then resolve to the same canonical tray identity.
        current = recording(generation_id=None)
        saved = {**current, 'id': 'saved-1', 'kind': 'audio', 'project_id': 'p'}
        metadata = {key:value for key,value in saved.items() if key != 'data'}
        ui, cloud, auto, module = fixtures.ComparisonUITests().prepare([metadata])
        ui.session_state['audio_result'] = current
        cloud.load_media.return_value = saved
        keys = []
        original = ui.text_input
        def name_input(label, *args, **kwargs):
            key = kwargs.get('key')
            self.assertNotIn(key, keys, 'Duplicate Streamlit widget key')
            keys.append(key)
            return original(label, *args, **kwargs)
        ui.text_input = name_input
        module.show_comparison({'id':'p'}, allow_demo=False)
        self.assertEqual(len(keys), 1)

    def test_duplicate_selected_options_render_one_name_widget(self):
        # Defend against stale/migrated picker state as well as library aliases.
        ui, cloud, auto, module = fixtures.ComparisonUITests().prepare()
        current = recording()
        ui.session_state['audio_result'] = current
        ui.multiselect = lambda *args, **kwargs: ['alias-a', 'alias-b']
        module.soundtrack_options = Mock(return_value={'alias-a': current, 'alias-b': dict(current)})
        ui.selectbox = lambda *args, **kwargs: 'All moods'
        keys = []
        original = ui.text_input
        def name_input(label, *args, **kwargs):
            key = kwargs.get('key')
            self.assertNotIn(key, keys, 'Duplicate Streamlit widget key')
            keys.append(key)
            return original(label, *args, **kwargs)
        ui.text_input = name_input
        module.show_comparison({'id':'p'}, allow_demo=False)
        self.assertEqual(len(keys), 1)

class ComparisonRenameTests(TestCase):
    def test_enter_updates_headings_picker_player_and_metadata_on_first_rerun(self):
        ui, cloud, auto, module = fixtures.ComparisonUITests().prepare()
        first = recording(id='saved-a', name='Old A')
        second = recording(data=b'other', id='saved-b', generation_id='generation-2', name='Old B')
        ui.session_state['audio_result'] = dict(first)
        ui.session_state['audio_versions'] = [dict(first), dict(second)]
        ui.session_state['_studio_version_history'] = {'p': [dict(first), dict(second)]}
        state = workspace(ui.session_state, 'p')
        ids = [remember_version(state, record) for record in (first, second)]
        state.update(clip_id=sha256(b'video').hexdigest(), clip_info={'duration': 10},
                     previews={preview_identity(b'video', state['versions'][i], 10): b'preview' for i in ids})
        ui.slider = lambda *a, **kw: 10
        headings, picker_names, radio_names, callbacks = [], [], [], {}
        ui.subheader = headings.append
        original_input = ui.text_input
        def text_input(label, **kw):
            callbacks[kw['key']] = (kw['on_change'], kw['args'])
            return original_input(label, **kw)
        ui.text_input = text_input
        original_picker = ui.multiselect
        def picker(label, options, **kw):
            picker_names[:] = [kw['format_func'](i) for i in options]
            return original_picker(label, options, **kw)
        ui.multiselect = picker
        def radio(label, options, **kw):
            radio_names[:] = [kw['format_func'](i) for i in options]
            return None
        ui.radio = radio
        module.create_preview = Mock()
        module.show_comparison({'id': 'p'}, b'video', allow_demo=False)
        selected = list(ui.session_state['comparison_tray'])
        for identity, name in zip(ids, ('Reflective piano', 'Warm synth')):
            key = f'version_name_p_{identity}'
            ui.session_state[key] = '  ' + name + '  '
            callback, args = callbacks[key]
            callback(*args)  # Streamlit invokes on_change before rerendering.
            headings.clear()
            module.show_comparison({'id': 'p'}, b'video', allow_demo=False)
            self.assertIn(name, [state['versions'][i]['name'] for i in ids])
            self.assertTrue(any(name in title for title in headings))
            self.assertTrue(any(name in title for title in picker_names))
            self.assertIn(name, radio_names)
            self.assertIn(name, module.render_player.call_args.args[1].values())
            self.assertEqual(ui.session_state[key], name)
            self.assertEqual(ui.session_state['comparison_tray'], selected)
        self.assertEqual(ui.session_state['audio_result']['version_name'], 'Reflective piano')
        self.assertEqual(ui.session_state['_studio_version_history']['p'][1]['name'], 'Warm synth')
        saved = [call.args[1] for call in auto.autosave_media.call_args_list]
        self.assertTrue(any(row.get('version_name') == 'Warm synth' for row in saved))
        module.create_preview.assert_not_called()

    def test_rename_keeps_identity_and_preview_and_rejects_empty_name(self):
        session = {}
        state = workspace(session, 'p')
        identity = remember_version(state, recording(name='Original'))
        version = state['versions'][identity]
        preview_key = preview_identity(b'video', version, 10)
        state['previews'][preview_key] = b'cached video'
        rename_version(session, 'p', identity, ' New name ')
        self.assertEqual(remember_version(state, recording(name='Original')), identity)
        self.assertEqual(version['name'], 'New name')
        self.assertEqual(preview_identity(b'video', version, 10), preview_key)
        self.assertEqual(state['previews'][preview_key], b'cached video')
        for invalid in ('   ', 'x' * 101):
            with self.assertRaises(ValueError):
                rename_version(session, 'p', identity, invalid)
        self.assertEqual(version['name'], 'New name')

    def test_rename_does_not_touch_another_take_or_project(self):
        session = {}
        state = workspace(session, 'p')
        identity = remember_version(state, recording(id='same-file', name='Original'))
        other = recording(id='same-file', generation_id='generation-2', name='Other take')
        foreign = recording(id='same-file', project_id='q', name='Private track')
        session['audio_versions'] = [other, foreign]
        rename_version(session, 'p', identity, 'Renamed')
        self.assertEqual([row['name'] for row in session['audio_versions']], ['Other take', 'Private track'])
        with self.assertRaises(ValueError):
            rename_version(session, 'q', identity, 'Wrong project')
        self.assertEqual(state['versions'][identity]['name'], 'Renamed')

    def test_blank_submission_restores_previous_name_and_shows_validation(self):
        ui, cloud, auto, module = fixtures.ComparisonUITests().prepare()
        state = workspace(ui.session_state, 'p')
        identity = remember_version(state, recording(name='Original'))
        key = f'version_name_p_{identity}'
        ui.session_state[key] = '  '
        module._commit_version_name('p', identity, key)
        self.assertEqual(ui.session_state[key], 'Original')
        self.assertIn('Enter a version name', state['rename_errors'][identity])
        ui.session_state[key] = 'Valid name'
        module._commit_version_name('p', identity, key)
        self.assertNotIn(identity, state['rename_errors'])


if __name__ == '__main__': main()
