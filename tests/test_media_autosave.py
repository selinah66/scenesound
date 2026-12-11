"""Offline autosave boundaries: idempotency, failed-save retry and ownership."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from media_autosave import ensure_saved
from comparison_state import workspace, remember_version, soundtrack_options


class AutosaveTests(TestCase):
    def setUp(self):
        self.state = {'firebase_session': 'verified'}
        self.backend = SimpleNamespace(save_audio=Mock(return_value='saved-a'),
            save_video=Mock(return_value='saved-v'), update_audio_metadata=Mock(return_value='saved-a'))
        self.record = {'data': b'completed', 'filename': 'track.mp3', 'mime': 'audio/mpeg', 'source': 'uploaded'}
        self.patch = patch.dict(sys.modules, {'cloud_storage': self.backend})
        self.patch.start();self.addCleanup(self.patch.stop)

    def test_upload_saved_once_across_reruns_and_new_record_dicts(self):
        original = dict(self.record)
        self.assertEqual(ensure_saved(self.state, 'p', self.record), 'saved-a')
        self.assertEqual(ensure_saved(self.state, 'p', original), 'saved-a')
        self.backend.save_audio.assert_called_once()
        self.assertEqual(original['id'], 'saved-a')

    def test_failed_write_is_not_marked_saved_or_automatically_retried(self):
        self.backend.save_audio.side_effect = RuntimeError('offline')
        with self.assertRaises(RuntimeError):ensure_saved(self.state, 'p', self.record)
        self.assertNotIn('id',self.record)
        with self.assertRaises(ValueError):ensure_saved(self.state, 'p', self.record)
        self.assertEqual(self.backend.save_audio.call_count, 1)
        self.backend.save_audio.side_effect = None
        ensure_saved(self.state, 'p', self.record, retry=True)
        self.assertEqual(self.backend.save_audio.call_count, 2)

    def test_rename_updates_existing_record_without_upload(self):
        ensure_saved(self.state, 'p', self.record)
        self.record['name'] = 'Quiet ending'
        ensure_saved(self.state, 'p', self.record)
        ensure_saved(self.state, 'p', self.record)
        self.backend.save_audio.assert_called_once()
        self.backend.update_audio_metadata.assert_called_once_with('verified','p','saved-a',{'version_name':'Quiet ending'})

    def test_renaming_back_to_an_earlier_name_writes_latest_metadata(self):
        self.record['name'] = 'Version A'
        ensure_saved(self.state, 'p', self.record)
        self.record['name'] = 'Reflective piano'
        ensure_saved(self.state, 'p', self.record)
        self.record['name'] = 'Version A'
        ensure_saved(self.state, 'p', self.record)
        ensure_saved(self.state, 'p', self.record)
        self.assertEqual(self.backend.update_audio_metadata.call_count, 2)
        self.assertEqual(self.backend.update_audio_metadata.call_args.args[-1], {'version_name': 'Version A'})
        self.backend.save_audio.assert_called_once()

    def test_uploader_rerun_does_not_undo_a_saved_rename(self):
        original = dict(self.record)
        ensure_saved(self.state, 'p', self.record)
        self.record['name'] = 'Reflective piano'
        ensure_saved(self.state, 'p', self.record)
        ensure_saved(self.state, 'p', original)
        self.backend.save_audio.assert_called_once()
        self.backend.update_audio_metadata.assert_called_once()

    def test_failed_rename_still_requires_explicit_retry(self):
        ensure_saved(self.state, 'p', self.record)
        self.record['name'] = 'Reflective piano'
        self.backend.update_audio_metadata.side_effect = RuntimeError('offline')
        with self.assertRaises(RuntimeError):
            ensure_saved(self.state, 'p', self.record)
        with self.assertRaises(ValueError):
            ensure_saved(self.state, 'p', self.record)
        self.backend.update_audio_metadata.assert_called_once()
        self.backend.update_audio_metadata.side_effect = None
        ensure_saved(self.state, 'p', self.record, retry=True)
        self.assertEqual(self.backend.update_audio_metadata.call_count, 2)
        self.backend.save_audio.assert_called_once()

    def test_same_file_in_different_project_is_saved_separately(self):
        ensure_saved(self.state,'p',dict(self.record))
        ensure_saved(self.state,'q',dict(self.record))
        self.assertEqual(self.backend.save_audio.call_count,2)

    def test_other_project_record_never_reaches_backend(self):
        with self.assertRaises(ValueError):
            ensure_saved(self.state, 'p', {**self.record,'project_id':'other'})
        self.backend.save_audio.assert_not_called()

    def test_video_id_returned_and_cache_invalidated_only_once(self):
        self.state['_comparison_library_index'] = {'project_id':'p'}
        self.state['saved_media_index'] = {'project_id':'p'}
        record={'data':b'footage','filename':'scene.mp4','mime':'video/mp4','source':'uploaded'}
        self.assertEqual(ensure_saved(self.state,'p',record,kind='video'),'saved-v')
        self.assertNotIn('saved_media_index',self.state)
        self.assertNotIn('_comparison_library_index',self.state)
        ensure_saved(self.state,'p',record,kind='video')
        self.backend.save_video.assert_called_once()


class PickerTests(TestCase):
    def test_saving_open_take_keeps_picker_key_and_avoids_duplicate_saved_file(self):
        state=workspace({},'p')
        identity=remember_version(state,{'data':b'a','filename':'a.mp3','mime':'audio/mpeg'})
        before=soundtrack_options(state,{})
        key=next(iter(before))
        state['versions'][identity]['id']='saved-a'
        after=soundtrack_options(state,{'saved-a':{'id':'saved-a','filename':'a.mp3'}})
        self.assertEqual(list(after),[key])

    def test_opening_saved_metadata_keeps_saved_picker_key(self):
        state=workspace({},'p')
        library={'saved-a':{'id':'saved-a','filename':'a.mp3'}}
        before=soundtrack_options(state,library)
        remember_version(state,{'data':b'a','filename':'a.mp3','id':'saved-a'})
        self.assertEqual(list(soundtrack_options(state,library)),list(before))

    def test_switching_project_drops_picker_names_and_audio(self):
        session={}
        old=workspace(session,'p');old['picker_keys']={'id':'private'}
        self.assertNotIn('picker_keys',workspace(session,'q'))




class ComparisonUITests(TestCase):
    def prepare(self, records=()):
        from test_studio_pages import FakeStreamlit
        class UI(FakeStreamlit):
            def __init__(self):
                super().__init__();self.labels=[];self.next_favorite=None
            def file_uploader(self,*a,**kw):return []
            def multiselect(self,label,options,**kw):
                self.labels.append(label)
                key=kw['key']
                if key not in self.session_state:self.session_state[key]=kw.get('default') or []
                return self.session_state[key]
            def radio(self,label,options,**kw):return self.next_favorite
            def expander(self,label,**kw):self.labels.append(label);return self
            def button(self,label,**kw):self.labels.append(label);return super().button(label,**kw)
        from test_backup_rendering import load
        ui=UI()
        cloud=SimpleNamespace(list_media=Mock(return_value=list(records)),load_media=Mock(),save_audio=Mock(),update_audio_metadata=Mock())
        backend=SimpleNamespace(get_project=Mock(),_clients=Mock())
        auto=SimpleNamespace(autosave_media=Mock())
        deps={'streamlit':ui,'cloud_storage':cloud,'firebase_backend':backend,'media_autosave':auto,
              'audio_playback':SimpleNamespace(play_audio=Mock()),
              'comparison_player.player':SimpleNamespace(render_player=Mock())}
        module=load('reviewer_comparison_ui','comparison_ui.py',deps)
        return ui,cloud,auto,module

    def test_saved_library_is_automatic_and_only_four_selected_files_load(self):
        records=[{'id':str(n),'filename':f'{n}.mp3','kind':'audio'} for n in range(6)]
        ui,cloud,auto,module=self.prepare(records)
        cloud.load_media.side_effect=lambda session, pid, mid:{'id':mid,'data':mid.encode(),'filename':mid+'.mp3','mime':'audio/mpeg'}
        module.show_comparison({'id':'p'},allow_demo=False)
        cloud.list_media.assert_called_once_with('offline-session','p',kind='audio',limit=100)
        self.assertEqual(cloud.load_media.call_count,4)
        self.assertIn('Soundtracks to compare (choose 2–4)',ui.labels)
        self.assertFalse({'Load project soundtracks','Add saved versions'} & set(ui.labels))
        module.show_comparison({'id':'p'},allow_demo=False)
        self.assertEqual(cloud.load_media.call_count,4)
        self.assertEqual(cloud.list_media.call_count,1)

    def test_video_render_is_explicit_and_selection_saves_once(self):
        ui,cloud,auto,module=self.prepare()
        record={'data':b'audio','filename':'a.mp3','mime':'audio/mpeg','id':'saved-a'}
        state=workspace(ui.session_state,'p')
        identity=remember_version(state,record)
        module.probe_video_metadata=Mock(return_value={'duration':10,'has_audio':False})
        module.create_preview=Mock(return_value=b'video-preview')
        module.save_choice=Mock(return_value='saved-a')
        module.show_comparison({'id':'p'},b'video',allow_demo=False)
        module.create_preview.assert_not_called()
        ui.clicks.add('Combine soundtracks with video')
        ui.next_favorite=identity
        module.show_comparison({'id':'p'},b'video',allow_demo=False)
        module.create_preview.assert_called_once()
        module.save_choice.assert_called_once()
        module.show_comparison({'id':'p'},b'video',allow_demo=False)
        module.create_preview.assert_called_once()
        module.save_choice.assert_called_once()
        self.assertTrue(any(call.kwargs.get('kind')=='video' for call in auto.autosave_media.call_args_list))

    def test_selection_failure_is_not_repeated_by_unrelated_rerun(self):
        ui,cloud,auto,module=self.prepare()
        state=workspace(ui.session_state,'p')
        ui.next_favorite=remember_version(state,{'data':b'audio','filename':'a.mp3','mime':'audio/mpeg'})
        module.save_choice=Mock(side_effect=RuntimeError('offline'))
        module.show_comparison({'id':'p'},allow_demo=False)
        module.show_comparison({'id':'p'},allow_demo=False)
        module.save_choice.assert_called_once()
        ui.clicks.add('Retry saving selection')
        module.show_comparison({'id':'p'},allow_demo=False)
        self.assertEqual(module.save_choice.call_count,2)


class EditorAutosaveTests(TestCase):
    def test_created_mix_saves_and_keeps_its_confirmed_id(self):
        from test_studio_pages import FakeStreamlit, load_editor, event
        ui=FakeStreamlit()
        editor=load_editor(ui,Mock(),Mock())
        def saved(state,pid,record):record['id']='confirmed';return 'confirmed'
        with patch.dict(sys.modules,{'media_autosave':SimpleNamespace(ensure_saved=Mock(side_effect=saved))}):
            reply=editor._handle_edit({**event(),'action':'stash'},{'id':'project'},None,None,cloud=True)
        self.assertTrue(reply['saved'])
        self.assertEqual(ui.session_state['edited_audio_versions'][-1]['id'],'confirmed')

    def test_failed_mix_save_keeps_render_available_for_download(self):
        from test_studio_pages import FakeStreamlit, load_editor, event
        ui=FakeStreamlit()
        editor=load_editor(ui,Mock(),Mock())
        with patch.dict(sys.modules,{'media_autosave':SimpleNamespace(ensure_saved=Mock(side_effect=RuntimeError('offline')))}):
            reply=editor._handle_edit({**event(),'action':'stash'},{'id':'project'},None,None,cloud=True)
        self.assertIn('could not be confirmed',reply['message'])
        self.assertTrue(ui.session_state['edited_audio_versions'][-1]['data'])
        self.assertNotIn('id',ui.session_state['edited_audio_versions'][-1])

if __name__ == '__main__':main()
