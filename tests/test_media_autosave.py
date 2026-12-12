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


class PreviewWorkerDispatchTests(TestCase):
    def test_worker_dispatch_passes_video_media_id_and_polls_result(self):
        import os
        from mvp import preview_cache
        from scene_preview import PreviewError

        class FakeSnap:
            def __init__(self, data, update_time=1):
                self._data = data
                self.exists = data is not None
                self.update_time = update_time
            def to_dict(self): return dict(self._data) if self._data is not None else None

        snaps = iter([
            FakeSnap({'lease_id': 'lease-1'}, 1),
            FakeSnap({'lease_id': 'lease-1'}, 1),
            FakeSnap({'media_id': 'final-video-id'}, 2),
        ])
        ref = SimpleNamespace(
            get=Mock(side_effect=lambda *a, **kw: next(snaps)),
            delete=Mock(),
            _client=SimpleNamespace(write_option=lambda **kw: kw),
        )
        db = SimpleNamespace(
            collection=lambda name: SimpleNamespace(
                document=lambda pid: SimpleNamespace(
                    collection=lambda sub: SimpleNamespace(document=lambda key: ref)
                )
            ),
            transaction=lambda: None,
            write_option=lambda **kw: kw,
        )
        with patch.object(preview_cache, 'get_project', return_value={'owner_id': 'uid-1'}), \
             patch.object(preview_cache, '_clients', return_value=(None, db)), \
             patch.object(preview_cache, '_claim', return_value=None), \
             patch.object(preview_cache, 'load_media', return_value={'data': b'worker-mp4'}) as load_media, \
             patch.object(preview_cache.time, 'sleep'), \
             patch.object(preview_cache.requests, 'post', return_value=SimpleNamespace(status_code=202)) as post, \
             patch.dict(os.environ, {'SCENESOUND_WORKER_URL': 'https://scenesound-worker.onrender.com', 'WORKER_SHARED_SECRET': 'sec'}):
            with patch.object(preview_cache, 'uuid4', return_value=SimpleNamespace(hex='lease-1')):
                data, cached = preview_cache.build_project_preview(
                    {'uid': 'uid-1'}, 'proj-1', b'video-bytes', b'audio-bytes', 5.0,
                    volume=1.0, fade=0.0, keep_original=False, original_volume=1.0,
                    source='selected', video_media_id='vid-media-1',
                )
        self.assertEqual(data, b'worker-mp4')
        self.assertTrue(cached)
        self.assertEqual(post.call_args.args[0], 'https://scenesound-worker.onrender.com/render-preview')
        self.assertEqual(post.call_args.kwargs['headers']['X-Worker-Secret'], 'sec')
        self.assertEqual(post.call_args.kwargs['json']['video_media_id'], 'vid-media-1')
        self.assertIsNone(post.call_args.kwargs['json']['video_b64'])
        load_media.assert_called_once_with({'uid': 'uid-1'}, 'proj-1', 'final-video-id')

        err_snaps = iter([
            FakeSnap({'lease_id': 'lease-2'}, 1),
            FakeSnap({'error': 'Worker FFmpeg failed'}, 2),
        ])
        ref.get.side_effect = lambda *a, **kw: next(err_snaps)
        ref.delete.reset_mock()
        with patch.object(preview_cache, 'get_project', return_value={'owner_id': 'uid-1'}), \
             patch.object(preview_cache, '_clients', return_value=(None, db)), \
             patch.object(preview_cache, '_claim', return_value=None), \
             patch.object(preview_cache.time, 'sleep'), \
             patch.object(preview_cache.requests, 'post', return_value=SimpleNamespace(status_code=202)), \
             patch.dict(os.environ, {'SCENESOUND_WORKER_URL': 'https://scenesound-worker.onrender.com', 'WORKER_SHARED_SECRET': 'sec'}):
            with patch.object(preview_cache, 'uuid4', return_value=SimpleNamespace(hex='lease-2')):
                with self.assertRaisesRegex(PreviewError, 'Worker FFmpeg failed'):
                    preview_cache.build_project_preview(
                        {'uid': 'uid-1'}, 'proj-1', b'video-bytes', b'audio-bytes', 5.0,
                        volume=1.0, fade=0.0, keep_original=False, original_volume=1.0,
                        source='selected',
                    )
        self.assertTrue(ref.delete.called)

    def test_worker_releases_only_confirmed_rejections(self):
        import os
        from firebase_backend import BackendError
        from mvp import preview_cache

        ref = SimpleNamespace(
            get=Mock(return_value=SimpleNamespace(exists=True, update_time=1, to_dict=lambda: {'lease_id': 'lease-3'})),
            delete=Mock(),
            _client=SimpleNamespace(write_option=lambda **kw: kw),
        )
        db = SimpleNamespace(
            collection=lambda name: SimpleNamespace(
                document=lambda pid: SimpleNamespace(
                    collection=lambda sub: SimpleNamespace(document=lambda key: ref)
                )
            ),
            transaction=lambda: None,
            write_option=lambda **kw: kw,
        )
        with patch.object(preview_cache, 'get_project', return_value={'owner_id': 'uid-1'}), \
             patch.object(preview_cache, '_clients', return_value=(None, db)), \
             patch.object(preview_cache, '_claim', return_value=None), \
             patch.object(preview_cache.requests, 'post') as post, \
             patch.dict(os.environ, {'SCENESOUND_WORKER_URL': 'https://scenesound-worker.onrender.com', 'WORKER_SHARED_SECRET': 'sec'}):
            with patch.object(preview_cache, 'uuid4', return_value=SimpleNamespace(hex='lease-3')):
                for status, released in ((403, True), (500, False), (504, False)):
                    with self.subTest(status=status):
                        ref.delete.reset_mock()
                        post.return_value = SimpleNamespace(status_code=status)
                        with self.assertLogs('mvp.preview_cache', level='WARNING') as logs:
                            with self.assertRaisesRegex(BackendError, f'HTTP {status}'):
                                preview_cache.build_project_preview(
                                    {'uid': 'uid-1'}, 'proj-1', b'video-bytes', b'audio-bytes', 5.0,
                                    volume=1.0, fade=0.0, keep_original=False, original_volume=1.0,
                                    source='selected',
                                )
                        self.assertTrue(any(str(status) in entry for entry in logs.output))
                        if released:
                            ref.delete.assert_called_once_with(option={'last_update_time': 1})
                        else:
                            ref.delete.assert_not_called()

    def test_worker_service_runs_without_streamlit_installed(self):
        import base64
        import importlib
        import json
        import os
        from fastapi import BackgroundTasks
        import cloud_storage
        import firebase_backend
        import worker_service

        lease_snap = SimpleNamespace(
            exists=True,
            update_time=1,
            to_dict=lambda: {'lease_id': 'lease-1', 'owner_id': 'uid-1', 'project_id': 'proj-1'},
        )
        preview_ref = SimpleNamespace(get=Mock(return_value=lease_snap), update=Mock())
        media_ref = SimpleNamespace(create=Mock())
        blob = SimpleNamespace(upload_from_string=Mock())
        bucket = SimpleNamespace(blob=Mock(return_value=blob))

        def project_subcollection(name):
            doc = preview_ref if name == 'preview_cache' else media_ref
            return SimpleNamespace(document=lambda _id: doc)

        db = SimpleNamespace(
            collection=lambda _name: SimpleNamespace(
                document=lambda _pid: SimpleNamespace(collection=project_subcollection)
            ),
            write_option=lambda **kw: kw,
        )

        firebase_backend._clients.cache_clear()
        try:
            with patch.dict(sys.modules, {'streamlit': None}), \
                 patch.dict(os.environ, {
                     'WORKER_SHARED_SECRET': 'sec',
                     'FIREBASE_SERVICE_ACCOUNT_JSON': json.dumps({'type': 'service_account'}),
                     'FIREBASE_STORAGE_BUCKET': 'test-bucket',
                 }), \
                 patch.object(firebase_backend.firebase_admin, 'get_app', side_effect=ValueError), \
                 patch.object(firebase_backend.credentials, 'Certificate', return_value='cred') as cert, \
                 patch.object(firebase_backend.firebase_admin, 'initialize_app', return_value='app'), \
                 patch.object(firebase_backend.firestore, 'client', return_value=db), \
                 patch.object(cloud_storage.storage, 'bucket', return_value=bucket):
                importlib.reload(worker_service)
                payload = worker_service.RenderPreviewRequest(
                    owner_id='uid-1',
                    project_id='proj-1',
                    cache_key='cache-1',
                    lease_id='lease-1',
                    duration=2.0,
                    volume=1.0,
                    fade=0.0,
                    keep_original=False,
                    original_volume=1.0,
                    source='selected',
                    audio_b64=base64.b64encode(b'audio-bytes').decode('ascii'),
                    video_b64=base64.b64encode(b'video-bytes').decode('ascii'),
                )
                tasks = BackgroundTasks()
                response = worker_service.render_preview(payload, tasks, x_worker_secret='sec')
                self.assertEqual(response.status_code, 202)
                self.assertEqual(len(tasks.tasks), 1)

                with patch.object(worker_service, 'create_preview', return_value=b'combined-mp4'):
                    worker_service._process_preview(payload)

                cert.assert_called_once_with({'type': 'service_account'})
                blob.upload_from_string.assert_called_once()
                media_ref.create.assert_called_once()
                preview_ref.update.assert_called_once()
                self.assertIn('media_id', preview_ref.update.call_args.args[0])
        finally:
            firebase_backend._clients.cache_clear()

if __name__ == '__main__':main()
