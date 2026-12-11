"""One consistent sidebar library/history; save errors remain recoverable."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from test_backup_rendering import UI as KeyUI, load
from test_studio_pages import app_dependencies, routing_modules
from studio_state import inputs

ROOT=Path(__file__).resolve().parents[1]

class Sidebar:
    def __init__(self, ui):self.ui=ui
    def __enter__(self):self.ui.in_sidebar=True;return self.ui
    def __exit__(self,*args):self.ui.in_sidebar=False

class UI(KeyUI):
    def __init__(self):
        super().__init__()
        self.sidebar=Sidebar(self);self.in_sidebar=False
        self.sections=[];self.notices=[]
    def expander(self,label,**kwargs):
        self.sections.append((label,self.in_sidebar))
        return super().expander(label,**kwargs)
    def button(self,label,**kwargs):
        self.register(kwargs)
        if label in self.clicks:self.clicks.remove(label);return True
        return False
    def caption(self,text,**kwargs):self.notices.append(str(text))

class LibrarySidebarTests(TestCase):
    def prepare(self,route='scene'):
        ui=UI();ui.route=route
        cloud=SimpleNamespace(CloudStorageError=RuntimeError,list_media=Mock(return_value=[]),
            load_media=Mock(),save_audio=Mock(),save_video=Mock())
        deps=app_dependencies(ui)
        deps['cloud_storage']=cloud
        deps['audio_playback']=SimpleNamespace(play_audio=Mock())
        deps['mvp.generation_jobs']=SimpleNamespace(get_attempt=Mock())
        deps['media_ui']=load('sidebar_media_under_test','media_ui.py',deps)
        return ui,deps,cloud

    def test_both_sections_appear_once_in_same_sidebar_order_on_every_studio_page(self):
        for route in ('scene','generate','preview','edit','compare'):
            with self.subTest(route=route):
                ui,deps,cloud=self.prepare(route)
                with routing_modules(deps):runpy.run_path(str(ROOT/'app.py'))
                sections=[item for item in ui.sections if item[0] in ('Project library','Version history')]
                self.assertEqual(sections,[('Project library',True),('Version history',True)])
                self.assertFalse(any(label=='Backup & restore' for label,_ in ui.sections))
                self.assertNotIn('restore_project_zip',ui.keys)

    def test_no_private_library_or_history_on_signed_out_home(self):
        ui,deps,cloud=self.prepare('home')
        ui.session_state.pop('firebase_session',None)
        with routing_modules(deps):runpy.run_path(str(ROOT/'app.py'))
        self.assertFalse(any(label in ('Project library','Version history') for label,_ in ui.sections))
        cloud.list_media.assert_not_called()

    def test_opening_version_from_another_page_opens_generate(self):
        ui,deps,cloud=self.prepare('preview')
        ui.session_state['_studio_version_history']={'project':[{
            'version_id':'v1','version':1,'id':'media-1','mood':'Calm','prompt':'Piano'}]}
        cloud.load_media.return_value={'id':'media-1','data':b'audio','filename':'piano.mp3',
            'mime':'audio/mpeg','kind':'audio','project_id':'project'}
        ui.clicks.add('Open version')
        with routing_modules(deps):runpy.run_path(str(ROOT/'app.py'))
        cloud.load_media.assert_called_once_with('offline-session','project','media-1')
        self.assertEqual(ui.switched_pages[-1].url_path,'generate')
        self.assertEqual(ui.session_state['audio_result']['data'],b'audio')

    def test_autosave_success_has_no_repeated_caption(self):
        import media_autosave
        ui=UI()
        with patch.dict(sys.modules,{'streamlit':ui}),patch.object(media_autosave,'ensure_saved',return_value='saved'):
            self.assertEqual(media_autosave.autosave_media({'id':'project'},{'data':b'audio'},key='retry'),'saved')
        self.assertEqual(ui.notices,[])

    def test_failed_autosave_still_has_explicit_retry(self):
        import media_autosave
        ui=UI()
        with patch.dict(sys.modules,{'streamlit':ui}),patch.object(media_autosave,'ensure_saved',side_effect=RuntimeError('offline')):
            self.assertIsNone(media_autosave.autosave_media({'id':'project'},{'data':b'audio'},key='retry'))
        self.assertIn('retry',ui.keys)

if __name__=='__main__':main()
