"""Page-2 import ordering and explicit, optional soundtrack revision checks."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch
import sys

from test_backup_rendering import load
from test_library_sidebar import UI as BaseUI
from test_studio_pages import app_dependencies
from studio_state import inputs, set_prompt

ROOT=Path(__file__).resolve().parents[1]

class UI(BaseUI):
    def __init__(self):
        super().__init__();self.pages=['scene','preview','compare'];self.events=[];self.choices={};self.fields=[];self.errors=[]
    def expander(self,label,**kwargs):
        self.events.append(('expander',label));return super().expander(label,**kwargs)
    def subheader(self,label,**kwargs):self.events.append(('subheader',label))
    def text_area(self,label,*args,**kwargs):
        self.events.append(('text_area',label));self.fields.append(kwargs.get('key'))
        return super().text_area(label,*args,**kwargs)
    def text_input(self,label,*args,**kwargs):
        self.fields.append(kwargs.get('key'))
        return self.session_state.get(kwargs.get('key'),kwargs.get('value',''))
    def selectbox(self,label,options,**kwargs):
        self.choices[label]=list(options)
        return self.session_state.get(kwargs.get('key'),options[0])
    def button(self,label,**kwargs):
        self.events.append(('button',label));return super().button(label,**kwargs)
    def error(self,text,**kwargs):self.errors.append(str(text))


def revision(ui):
    module=load('revision_workflow_under_test','studio_pages/revisions.py',{'streamlit':ui})
    state=inputs(ui.session_state,'project')
    set_prompt(ui.session_state,'project','Quiet piano for a nighttime scene. No vocals.')
    parent={'version_id':'v1','version':1,'prompt':state['prompt'],'mood':'Calm','duration':10,
            'preferences_snapshot':{},'data':b'existing-recording'}
    ui.session_state['_studio_version_history']={'project':[parent]}
    return module,state,parent


class PageTwoWorkflowTests(TestCase):
    def test_existing_audio_is_before_prompt_and_generation(self):
        ui=UI();set_prompt(ui.session_state,'project','Quiet piano. No vocals.')
        deps=app_dependencies(ui)
        deps['audio_playback']=SimpleNamespace(play_audio=Mock())
        deps['studio_pages.revisions']=SimpleNamespace(**{name:Mock(return_value=[]) for name in
            ('history','remember_version','complete_revision','begin_prompt_edit','render')})
        deps['generation_ui'].generation_controls.side_effect=lambda *args,**kw:ui.events.append(('generate','controls'))
        module=load('page_two_order_under_test','studio_pages/generate.py',deps)
        with patch.dict(sys.modules,deps):
            module.render({'id':'project'},ROOT,{'scene':'scene','preview':'preview','compare':'compare'})
        self.assertLess(ui.events.index(('expander','Use existing audio instead (optional)')),
                        ui.events.index(('text_area','Audio instructions')))
        self.assertLess(ui.events.index(('text_area','Audio instructions')),ui.events.index(('generate','controls')))

    def test_revision_follows_audio_before_continuation_actions(self):
        ui=UI();set_prompt(ui.session_state,'project','Quiet piano. No vocals.')
        ui.session_state['audio_result']={'data':b'recording','filename':'piano.mp3','mime':'audio/mpeg',
            'prompt':'Quiet piano. No vocals.','generation_id':'gen-1'}
        deps=app_dependencies(ui)
        deps['audio_playback']=SimpleNamespace(play_audio=Mock(side_effect=lambda record:ui.events.append(('audio','play'))))
        deps['studio_pages.revisions']=SimpleNamespace(**{name:Mock(return_value=[]) for name in
            ('history','remember_version','complete_revision','begin_prompt_edit','render')})
        deps['studio_pages.revisions'].render.side_effect=lambda *a,**kw:ui.events.append(('revision','visible'))
        module=load('page_two_result_order_under_test','studio_pages/generate.py',deps)
        with patch.dict(sys.modules,deps):
            module.render({'id':'project'},ROOT,{'scene':'scene','preview':'preview','compare':'compare'})
        self.assertLess(ui.events.index(('audio','play')),ui.events.index(('revision','visible')))
        self.assertLess(ui.events.index(('revision','visible')),ui.events.index(('button','Use this audio with video →')))

    def test_revision_is_visible_without_expanding_a_section(self):
        ui=UI();module,state,_=revision(ui)
        module.render({'id':'project'},state)
        self.assertIn('revision_panel',ui.containers)
        self.assertIn(('subheader','Revise your soundtrack'),ui.events)
        self.assertFalse(any(kind=='expander' for kind,label in ui.events))
        self.assertIn('More cinematic',ui.choices['How should the next version sound?'])
        self.assertFalse(any(kind=='button' and label in module.QUICK_SUGGESTIONS for kind,label in ui.events))

    def test_selecting_a_direction_alone_never_changes_prompt(self):
        ui=UI();module,state,_=revision(ui)
        ui.session_state['project_revision_direction']='More cinematic'
        original=state['prompt']
        module.render({'id':'project'},state)
        self.assertEqual(state['prompt'],original)
        self.assertNotIn('active_parent_version_id',ui.session_state)

    def test_custom_adjectives_and_original_exclusions_reach_revised_prompt(self):
        ui=UI();module,state,parent=revision(ui)
        ui.session_state.update(project_revision_direction=module.CUSTOM_DIRECTION,
            project_revision_custom_direction='dreamier, warmer, more spacious',
            project_conv_feedback='Keep the piano and make the ending quieter.')
        ui.clicks.add('Update prompt with these changes')
        module.render({'id':'project'},state)
        self.assertIn('dreamier, warmer, more spacious',state['prompt'])
        self.assertIn('No vocals.',state['prompt'])
        self.assertIn('Keep the piano',state['prompt'])
        self.assertEqual(ui.session_state['active_parent_version_id'],'v1')
        self.assertEqual(parent['data'],b'existing-recording')
        self.assertIn('project_revision_custom_direction',ui.fields)

    def test_free_text_works_without_choosing_a_direction(self):
        ui=UI();module,state,_=revision(ui)
        ui.session_state['project_conv_feedback']='Keep the rain, remove the siren.'
        ui.clicks.add('Update prompt with these changes')
        module.render({'id':'project'},state)
        self.assertIn('remove the siren',state['prompt'])
        self.assertNotIn('project_revision_custom_direction',ui.fields)

    def test_empty_custom_description_does_not_overwrite_prompt(self):
        ui=UI();module,state,_=revision(ui)
        original=state['prompt']
        ui.session_state['project_revision_direction']=module.CUSTOM_DIRECTION
        ui.clicks.add('Update prompt with these changes')
        module.render({'id':'project'},state)
        self.assertEqual(state['prompt'],original)
        self.assertTrue(ui.errors)

    def test_request_composition_preserves_words_and_validates_limits(self):
        ui=UI();module,_,_=revision(ui)
        self.assertEqual(module.revision_request('More cinematic'),'Make the soundtrack more cinematic.')
        self.assertIn('silvery and dreamlike',module.revision_request(module.CUSTOM_DIRECTION,'silvery and dreamlike'))
        for args in [(module.NO_DIRECTION,'',''),(module.CUSTOM_DIRECTION,'x'*161,''),
                     (module.NO_DIRECTION,'','x'*1001),('invalid','','notes')]:
            with self.subTest(args=args),self.assertRaises(ValueError):module.revision_request(*args)

    def test_no_revision_panel_before_any_recording_exists(self):
        ui=UI();module=load('empty_revision_under_test','studio_pages/revisions.py',{'streamlit':ui})
        state=inputs(ui.session_state,'project')
        module.render({'id':'project'},state)
        self.assertNotIn('revision_panel',ui.containers)

if __name__=='__main__':main()
