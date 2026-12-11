"""Saved media types must map to editable soundtrack categories."""
from unittest import TestCase, main
from unittest.mock import Mock, patch

from test_studio_pages import FakeStreamlit, load_editor


class EditorCategoryTests(TestCase):
    def test_saved_audio_uses_sound_direction_instead_of_storage_kind(self):
        editor = load_editor(FakeStreamlit(), Mock(), Mock())
        for audio_type, expected in (
            ('Ambience', 'Ambience'), ('Sound effect', 'Action & Foley'),
            ('Instrumental music', 'Music'),
        ):
            with self.subTest(audio_type=audio_type), patch.object(editor, 'normalise_audio', return_value=b'PCM'):
                result = editor._record({'id': 'p'}, {'data': b'audio', 'kind': 'audio',
                    'filename': 'track.wav', 'signature': ('A street', 'Calm', audio_type, 10)},
                    0, seed=False, state={})
                self.assertEqual(result['kind'], expected)

    def test_explicit_editor_category_wins_and_missing_metadata_has_a_valid_default(self):
        editor = load_editor(FakeStreamlit(), Mock(), Mock())
        for kind, expected in (('Ambience', 'Ambience'), ('Action & Foley', 'Action & Foley'),
                               ('Music', 'Music'), ('audio', 'Music'), (None, 'Music')):
            with self.subTest(kind=kind), patch.object(editor, 'normalise_audio', return_value=b'PCM'):
                result = editor._record({'id': 'p'}, {'data': b'audio', 'kind': kind,
                    'filename': 'track.wav'}, 0, seed=False, state={})
                self.assertEqual(result['kind'], expected)


if __name__ == '__main__':
    main()
