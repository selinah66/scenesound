"""Regression checks for open/saved aliases producing duplicate comparison cards."""
from hashlib import sha256
from unittest import TestCase, main
from unittest.mock import Mock

from comparison_state import workspace, remember_version, soundtrack_options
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

if __name__ == '__main__': main()
