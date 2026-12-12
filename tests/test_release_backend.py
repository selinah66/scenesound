"""Offline checks for registration, project persistence and portable recovery."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock,patch
from zipfile import ZipFile,ZIP_DEFLATED
import test_firebase_backend as auth_tests
from audio_metadata import validate_metadata

ROOT=Path(__file__).resolve().parents[1]
class BackendError(RuntimeError): pass
class Conflict(Exception): pass

class Ref:
    def __init__(self,db,path): self.db,self.path=db,path
    def collection(self,name): return Collection(self.db,self.path+(name,))
    def get(self,**kw):
        data,version=self.db.rows.get(self.path,(None,None))
        return types.SimpleNamespace(to_dict=lambda:deepcopy(data),update_time=version,exists=data is not None)
    def create(self,data,**kw):
        if self.path in self.db.rows: raise Conflict()
        return self._write(data)
    def update(self,data,option=None,**kw):
        if self.path not in self.db.rows or self.db.rows[self.path][1]!=option: raise Conflict()
        return self._write(data)
    def _write(self,data):
        self.db.clock+=1
        self.db.rows[self.path]=(deepcopy(data),self.db.clock)
        return types.SimpleNamespace(update_time=self.db.clock)
class Collection:
    def __init__(self,db,path): self.db,self.path=db,path
    def document(self,name): return Ref(self.db,self.path+(name,))
class DB:
    def __init__(self): self.rows={}; self.clock=0
    def collection(self,name): return Collection(self,(name,))
    def write_option(self,last_update_time): return last_update_time

def module(name,filename,deps):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    value=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,deps): spec.loader.exec_module(value)
    return value

class RegistrationTests(unittest.TestCase):
    def setUp(self): auth_tests.OwnershipTests.setUp(self)
    def test_signup_uses_firebase_policy_and_creates_client_profile(self):
        backend=auth_tests.backend
        self.db.collection('profiles').document('A').delete()
        self.claims['A']['email_verified']=False
        backend.requests.post.reset_mock()
        backend.requests.post.return_value=Mock(status_code=200,json=lambda:{'idToken':'A'})
        st=types.SimpleNamespace(secrets={'firebase':{'web_api_key':'test-project-key'}})
        with patch.dict(sys.modules,{'streamlit':st}):
            pending=backend.sign_up('person@example.test','test-password','Selina')
        self.assertTrue(pending['verification_required'])
        self.assertEqual(self.db.collection('profiles').document('A').get().to_dict()['role'],'client')
        self.assertEqual(self.db.collection('profiles').document('A').get().to_dict()['display_name'],'Selina')
        self.assertTrue(backend.requests.post.call_args_list[0].args[0].endswith('accounts:signUp'))
        self.assertTrue(backend.requests.post.call_args_list[1].args[0].endswith('accounts:sendOobCode'))
        self.assertNotIn('role',backend.requests.post.call_args_list[0].kwargs['json'])
        with self.assertRaises(backend.BackendError):
            backend.get_profile(pending)
    def test_short_password_is_rejected_before_http(self):
        backend=auth_tests.backend
        backend.requests.post.reset_mock()
        with self.assertRaises(backend.BackendError): backend.sign_up('a@example.test','short')
        backend.requests.post.assert_not_called()
    def test_unconfirmed_signup_does_not_automatically_repeat(self):
        backend=auth_tests.backend
        backend.requests.post.reset_mock()
        backend.requests.post.side_effect=backend.requests.RequestException('interrupted')
        self.addCleanup(lambda:setattr(backend.requests.post,'side_effect',None))
        with patch.dict(sys.modules,{'streamlit':types.SimpleNamespace(secrets={'firebase':{'web_api_key':'test'}})}):
            with self.assertRaisesRegex(backend.BackendError,'Try signing in'):
                backend.sign_up('a@example.test','test-password')
        backend.requests.post.assert_called_once()

class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.db=DB();self.owners={'p':'A'};self.user={'uid':'A'}
        def owner(session,pid):
            if self.owners.get(pid)!=session.get('uid'): raise BackendError('access denied')
            return {'id':pid,'owner_id':session['uid'],'title':'Test scene'}
        self.owner=owner
        self.media=[]
        self.cloud=types.SimpleNamespace(list_media=Mock(return_value=self.media),load_media=Mock(),save_audio=Mock(),save_video=Mock())
        deps={'firebase_backend':types.SimpleNamespace(BackendError=BackendError,_clients=lambda:(None,self.db),get_project=owner),
              'firebase_admin':types.SimpleNamespace(firestore=types.SimpleNamespace(SERVER_TIMESTAMP='timestamp')),
              'google.api_core.exceptions':types.SimpleNamespace(AlreadyExists=Conflict,FailedPrecondition=Conflict,PreconditionFailed=Conflict)}
        self.state=module('release_state','project_state.py',deps)
        self.cloud_context=patch.dict(sys.modules,{'cloud_storage':self.cloud})
        self.cloud_context.start();self.addCleanup(self.cloud_context.stop)
    def test_state_restores_prompt_and_feedback_without_binary_media(self):
        session={'firebase_session':self.user}
        self.state.inputs(session,'p')['prompt']='Quiet piano'
        session['active_feedback_text']='Softer'
        session['_studio_version_history']={'p':[{'version':1,'version_id':'g1','data':b'private-audio','prompt':'Piano','preferences_snapshot':{'keeps':['piano']}}]}
        snapshot=self.state.capture(session,'p')
        self.assertNotIn('data',snapshot['history'][0])
        version=self.state.save_document(self.user,'p',snapshot,None)
        loaded,saved_version=self.state.load_document(self.user,'p')
        restored={}
        self.state.restore(restored,'p',loaded)
        self.assertEqual(restored['studio_inputs']['prompt'],'Quiet piano')
        self.assertEqual(restored['active_feedback_text'],'Softer')
        self.assertEqual(restored['audio_versions'][0]['preferences_snapshot'],{'keeps':['piano']})
        self.assertEqual(version,saved_version)
    def test_other_account_cannot_read_or_save_project_state(self):
        for action in [lambda:self.state.load_document({'uid':'B'},'p'),lambda:self.state.save_document({'uid':'B'},'p',{},None)]:
            with self.assertRaisesRegex(BackendError,'access denied'): action()
        self.assertEqual(self.db.rows,{})
    def test_stale_browser_save_is_rejected(self):
        version=self.state.save_document(self.user,'p',{},None)
        self.state.save_document(self.user,'p',{'brief':{'prompt':'New draft'}},version)
        with self.assertRaisesRegex(BackendError,'another browser'):
            self.state.save_document(self.user,'p',{'brief':{'prompt':'Stale draft'}},version)
        current,_=self.state.load_document(self.user,'p')
        self.assertEqual(current['brief']['prompt'],'New draft')
    def test_first_create_race_does_not_overwrite(self):
        self.state.save_document(self.user,'p',{},None)
        with self.assertRaises(BackendError): self.state.save_document(self.user,'p',{},None)
    def test_library_round_trip_and_foreign_bin_are_validated(self):
        library={'bins':[['unsorted','Unsorted'],['reflective','Reflective']], 'assignments':{'g1':'reflective'},'names':{'g1':'Quiet ending'}}
        self.state.save_document(self.user,'p',library,None,'library')
        self.assertEqual(self.state.load_document(self.user,'p','library')[0],library)
        with self.assertRaises(BackendError): self.state.validate_library({**library,'assignments':{'g1':'missing'}})
    def test_library_labels_update_open_audio_and_comparison(self):
        audio={'generation_id':'g1','mood':'Calm','name':'Old'}
        tray={'generation_id':'g1','mood':'Calm','name':'Old'}
        session={'audio_result':audio,'comparison_workspace':{'project_id':'p','versions':{'take':tray}}}
        library={'bins':[['unsorted','Unsorted'],['reflective','Reflective']], 'assignments':{'g1':'reflective'},'names':{'g1':'Quiet ending'}}
        self.state.apply_library_labels(session,'p',library)
        self.assertEqual((audio['mood'],tray['name']),('Reflective','Quiet ending'))
    def test_invalid_state_cannot_store_roles_tokens_or_binary(self):
        for data in [{'role':'admin'},{'brief':{'video':b'secret'}},{'active':{'id_token':'secret'}},{'brief':{'duration':float('nan')}}]:
            with self.assertRaises(BackendError): self.state.validate_state(data)
    def test_initialize_restores_saved_versions_without_downloading_audio(self):
        self.media.append({'id':'media1','generation_id':'g1','source':'generated','filename':'v1.mp3','mime':'audio/mpeg','prompt':'Piano','duration':10,'mood':'Calm'})
        session={'firebase_session':self.user}
        self.state.initialize(session,'p')
        self.assertEqual(session['audio_versions'][0]['version_id'],'g1')
        self.assertEqual(session['audio_versions'][0]['id'],'media1')
        self.cloud.load_media.assert_not_called()
        self.state.sync(session,'p')
        saved,_=self.state.load_document(self.user,'p')
        self.assertEqual(saved['history'][0]['prompt'],'Piano')
    def backup_module(self):
        def create(session,title):
            self.owners['new-project']=session['uid'];return 'new-project'
        deps={'project_state':self.state,
              'firebase_backend':types.SimpleNamespace(BackendError=BackendError,get_project=self.owner,create_project=create),
              'cloud_storage':self.cloud}
        return module('release_backup','project_backup.py',deps)
    def archive(self,changes=None,extra=None):
        payload=b'ID3test-audio'
        manifest={'format':'scenesound-project','schema_version':1,'title':'Test','workspace':self.state.validate_state({}),
                  'library':self.state.validate_library({}),'media':[{'archive_path':'media/000.mp3','previous_id':'old-id','filename':'take.mp3','mime':'audio/mpeg',
                   'prompt':'Piano','source':'generated','duration':10,'sha256':sha256(payload).hexdigest(),'metadata':{}}]}
        if changes: changes(manifest)
        out=BytesIO()
        with ZipFile(out,'w',ZIP_DEFLATED) as z:
            z.writestr('manifest.json',json.dumps(manifest));z.writestr('media/000.mp3',payload)
            if extra:z.writestr(*extra)
        return out.getvalue()
    def test_backup_validates_all_files_before_creating_project(self):
        backup=self.backup_module()
        with self.assertRaises(BackendError): backup.inspect_backup(self.archive(extra=('../outside.txt',b'bad')))
        self.assertNotIn('new-project',self.owners)
    def test_bad_checksum_is_rejected(self):
        backup=self.backup_module()
        with self.assertRaises(BackendError): backup.inspect_backup(self.archive(lambda m:m['media'][0].update(sha256='wrong')))
    def test_oversized_filename_is_rejected_before_restore(self):
        backup=self.backup_module()
        with self.assertRaises(BackendError): backup.inspect_backup(self.archive(lambda m:m['media'][0].update(filename='a'*170+'.mp3')))
    def test_backup_cannot_restore_roles_or_ownership(self):
        backup=self.backup_module()
        with self.assertRaises((BackendError,ValueError)):
            backup.inspect_backup(self.archive(lambda m:m['media'][0]['metadata'].update(owner_id='B')))
    def test_restore_creates_new_project_for_current_user_without_ai_jobs(self):
        backup=self.backup_module()
        self.cloud.save_audio.return_value='new-media'
        pid=backup.restore_project({'uid':'B'},self.archive())
        self.assertEqual(self.owners[pid],'B')
        self.cloud.save_audio.assert_called_once()
        self.assertEqual(self.cloud.save_audio.call_args.args[:2],({'uid':'B'},'new-project'))
        self.assertTrue(any(path[-2:]==('workspace','state') for path in self.db.rows))
        self.assertFalse(any('generation' in path or 'generation_daily_usage' in path for path in self.db.rows))
    def test_export_contains_saved_media_but_no_session_secrets(self):
        self.media.append({'id':'media1','size_bytes':5})
        self.cloud.load_media.return_value={'id':'media1','filename':'take.mp3','mime':'audio/mpeg','kind':'audio','source':'generated','data':b'audio'}
        backup=self.backup_module()
        content=backup.export_project(self.user,'p')
        manifest,files=backup.inspect_backup(content)
        self.assertEqual(files[0][1],b'audio')
        self.assertNotIn('owner_id',manifest)
        self.assertNotIn('session',manifest)
    def test_export_and_restore_into_separate_test_project(self):
        self.state.save_document(self.user,'p',{'brief':{'prompt':'Rain on glass'}},None)
        self.state.save_document(self.user,'p',{'bins':[['unsorted','Unsorted'],['rain','Rain']],'assignments':{'g1':'rain'},'names':{'g1':'Wet street'}},None,'library')
        self.media.append({'id':'media1','size_bytes':5})
        self.cloud.load_media.return_value={'id':'media1','filename':'take.mp3','mime':'audio/mpeg','kind':'audio','source':'generated','prompt':'Rain on glass','duration':10,'data':b'audio'}
        self.cloud.save_audio.return_value='restored-media-1'
        backup=self.backup_module()
        archive=backup.export_project(self.user,'p')
        with self.assertRaisesRegex(BackendError,'access denied'):
            backup.export_project({'uid':'B'},'p')
        manifest,files=backup.inspect_backup(archive)
        self.assertEqual(len(files),1)
        self.assertNotIn('owner_id',manifest)
        restored_id=backup.restore_project(self.user,archive,title='Backup Restore Verification')
        self.assertNotEqual(restored_id,'p')
        self.assertEqual(self.owners[restored_id],'A')
        restored_state,_=self.state.load_document(self.user,restored_id)
        restored_library,_=self.state.load_document(self.user,restored_id,'library')
        self.assertEqual(restored_state['brief']['prompt'],'Rain on glass')
        self.assertEqual(restored_library['names']['g1'],'Wet street')
        self.cloud.save_audio.assert_called_once()
        self.assertEqual(self.cloud.save_audio.call_args.args[:2],(self.user,restored_id))

    def test_firebase_index_and_backup_ops_config_is_valid(self):
        from tools import firestore_backup_ops
        self.assertEqual(firestore_backup_ops.validate_firebase_config(ROOT), [])
        cmds = firestore_backup_ops.backup_commands('prod-proj', 'staging-proj', 'gs://my-backups')
        self.assertTrue(any('firestore:indexes' in cmd for cmd in cmds))
        self.assertTrue(any('backups schedules create' in cmd and '--retention=7d' in cmd for cmd in cmds))
        self.assertTrue(any('firestore export gs://my-backups/' in cmd for cmd in cmds))
        self.assertTrue(any('firestore import gs://my-backups/' in cmd and '--project=staging-proj' in cmd for cmd in cmds))

class JobValidationTests(unittest.TestCase):
    def test_invalid_requests_are_rejected_before_reservation_or_provider(self):
        import test_audio_metadata as fixtures
        deps=fixtures.dependencies()
        deps["mvp.provider_usage"] = types.SimpleNamespace(observe=Mock())
        deps['mvp.generation_usage']=types.SimpleNamespace(daily_limit=Mock(),daily_ref=Mock(),utc_day=Mock())
        provider=Mock()
        deps['mvp.audio']=types.SimpleNamespace(StableAudioError=BackendError,fetch_audio_result=Mock(),start_audio_generation=provider)
        jobs=fixtures.load_module('release_job_validation','mvp/generation_jobs.py',deps)
        jobs.get_project.return_value={'owner_id':'A'}
        jobs._reserve=Mock()
        for prompt,duration,signature in [(123,10,('Scene','Calm','Ambience',10)),('',10,('Scene','Calm','Ambience',10)),('Rain',10,('Scene','Calm','Ambience',20))]:
            with self.assertRaises(ValueError):jobs.submit({},'p',None,prompt,duration,signature,'not-a-real-key')
        jobs._reserve.assert_not_called();provider.assert_not_called()

if __name__=='__main__':unittest.main()
