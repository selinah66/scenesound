"""Prompt-revision controls shared by the paged Generate screen.

History here is session-scoped. Durable job/media persistence remains in the
existing generation_jobs/cloud_storage modules.
"""
from hashlib import sha256
import streamlit as st
from mvp.iteration import (
    INTENSITY_OPTIONS, PACING_OPTIONS, REFINEMENT_TAGS, TONE_OPTIONS,
    build_iteration_report, build_revised_prompt, create_version_record,
    has_actionable_feedback, merge_preferences, summarize_feedback,
)
from mvp.refinement import QUICK_SUGGESTIONS, interpret_conversational_feedback
from studio_state import set_prompt, signature, change_field


def history(project):
    """Keep version records isolated by project, including across page changes."""
    histories = st.session_state.setdefault('_studio_version_history', {})
    records = histories.setdefault(project['id'], [])
    st.session_state['audio_versions'] = records
    return records


def remember_version(project, state, result):
    if not result or not isinstance(result.get('data'), (bytes, bytearray)):
        return
    if result.get('project_id') not in (None, project['id']):
        return
    versions = history(project)
    identity = str(result.get('generation_id') or result.get('id') or sha256(result['data']).hexdigest())
    for item in versions:
        if item.get('version_id') == identity:
            for field in ('version_name', 'mood', 'revision_detail', 'filename', 'mime', 'id', 'attempt_id', 'data'):
                if field in result:
                    item[field] = result[field]
            return
    request = result.get('signature') or signature(state)
    request = tuple(request)
    request_scene, request_mood, request_type, request_duration = request[:4] if len(request) >= 4 else signature(state)
    parent_id = result.get('parent_version_id')
    parent = next((item for item in versions if parent_id and parent_id in (
        item.get('version_id'), item.get('generation_id'))), None)
    # Never label an older completed request with the currently edited brief.
    active_parent = parent_id and parent_id == st.session_state.get('active_parent_version_id')
    prefs = dict(st.session_state.get('retained_preferences') or {}) if active_parent else {}
    feedback = st.session_state.get('active_feedback_struct') if active_parent else None
    record = create_version_record(
        version=len(versions) + 1, data=bytes(result['data']),
        prompt=result.get('prompt') or '', duration=result.get('duration') or request_duration,
        scene=request_scene, mood=request_mood, audio_type=request_type, signature=request,
        source=result.get('source') or 'generated', generation_id=result.get('generation_id'),
        parent_version=parent.get('version') if parent else None, parent_version_id=parent_id,
        feedback_from_parent=feedback, preferences_snapshot=prefs,
    )
    record.update(version_id=identity, project_id=project['id'])
    for field in ('filename', 'mime', 'version_name', 'revision_detail', 'id', 'feedback', 'attempt_id'):
        if field in result:
            record[field] = result[field]
    versions.append(record)
    st.session_state[f"{project['id']}_pending_revision_parent"] = identity


def complete_revision(project, state, result):
    """Record a finished revision before clearing the draft's parent metadata."""
    remember_version(project, state, result)
    parent_id = st.session_state.get('active_parent_version_id')
    if (result and parent_id and result.get('parent_version_id') == parent_id
            and result.get('prompt') == state.get('prompt')
            and tuple(result.get('signature') or ()) == signature(state)):
        for key in ('active_parent_version_id', 'active_feedback_text', 'active_feedback_struct', 'retained_preferences'):
            st.session_state.pop(key, None)


def _open_prompt_editor(project, pages, notice):
    pid = project['id']
    parent_id = st.session_state.get('active_parent_version_id')
    parent = next((item for item in history(project) if item['version_id'] == parent_id), None)
    label = f"Version {parent['version']}" if parent else 'the selected soundtrack'
    if parent and parent.get('version_name'):
        label += f" · {parent['version_name']}"
    st.session_state.update({
        f'{pid}_prompt_edit_mode': True,
        f'{pid}_edit_prompt_context': label,
        f'{pid}_sync_brief_for_edit': True,
        f'{pid}_scroll_to_prompt': True,
        '_revision_notice': notice,
    })
    if pages is not None:
        st.switch_page(pages['scene'])
    else:
        st.rerun()


def begin_prompt_edit(project, state, result, pages):
    """Open the completed version's prompt; preserve an in-progress revision of it."""
    if not result:
        return
    if result.get('project_id') not in (None, project['id']):
        st.warning('Open a soundtrack from this project before editing its prompt.')
        return
    remember_version(project, state, result)
    parent_id = str(result.get('generation_id') or result.get('id') or sha256(result['data']).hexdigest())
    continuing = st.session_state.get('active_parent_version_id') == parent_id and bool(state.get('prompt'))
    if not continuing:
        prompt = result.get('prompt')
        if not prompt:
            st.warning('This soundtrack has no saved prompt. Create a new prompt on Describe scene to try another direction.')
            return
        # Keep revision request metadata consistent with the actual parent audio.
        request = tuple(result.get('signature') or ())
        if len(request) >= 4:
            scene, mood, kind, duration = request[:4]
            change_field(st.session_state, project['id'], 'scene', scene)
            presets = ['Tense', 'Calm', 'Melancholic', 'Joyful', 'Urgent']
            change_field(st.session_state, project['id'], 'mood', mood if mood in presets else 'Custom')
            change_field(st.session_state, project['id'], 'custom_mood', '' if mood in presets else str(mood))
            change_field(st.session_state, project['id'], 'audio_type', kind)
            change_field(st.session_state, project['id'], 'duration', duration)
        set_prompt(st.session_state, project['id'], prompt)
        parent = next((item for item in history(project) if item['version_id'] == parent_id), {})
        st.session_state.update(
            active_parent_version_id=parent_id, active_feedback_text='', active_feedback_struct=None,
            retained_preferences=dict(parent.get('preferences_snapshot') or {}),
        )
    _open_prompt_editor(project, pages, 'Edit the instructions below, then return to Generate audio.')


def _apply_revision(project, prompt, parent_id, feedback, preferences, notice, pages=None):
    set_prompt(st.session_state, project['id'], prompt)
    st.session_state.update(
        active_parent_version_id=parent_id,
        active_feedback_struct=feedback,
        active_feedback_text=summarize_feedback(feedback),
        retained_preferences=preferences,
        _revision_notice=notice,
    )
    _open_prompt_editor(project, pages, notice)


def render(project, state, pages=None):
    versions = history(project)
    if not versions:
        return
    pid = project['id']
    with st.expander('Revise a soundtrack', expanded=False):
        st.caption('Describe changes and review the revised prompt. Only Generate audio creates another soundtrack.')
        by_id = {item['version_id']: item for item in versions}
        key = f'{pid}_revision_parent_id'
        pending = st.session_state.pop(f'{pid}_pending_revision_parent', None)
        if pending in by_id:
            st.session_state[key] = pending
        if st.session_state.get(key) not in by_id:
            st.session_state[key] = versions[-1]['version_id']
        def label(identity):
            item = by_id[identity]
            text = f"v{item['version']} · {item.get('version_name') or item.get('mood') or 'Soundtrack'} ({item.get('duration')}s)"
            return text + (f" · from v{item['parent_version']}" if item.get('parent_version') else '')
        parent_id = st.selectbox('Base version to revise', list(reversed(by_id)), format_func=label, key=key)
        parent = by_id[parent_id]
        base_prompt = parent.get('prompt') or state['prompt'] or ''
        prior = dict(parent.get('preferences_snapshot') or {})
        message_key = f'{pid}_conv_feedback'
        cols = st.columns(3)
        for index, suggestion in enumerate(QUICK_SUGGESTIONS):
            if cols[index % 3].button(suggestion, key=f'{pid}_quick_{index}'):
                st.session_state[message_key] = suggestion
        message = st.text_input('What should stay or change?', key=message_key,
                                 placeholder='Keep the rain, remove sirens, and make it softer')
        if st.button('Draft revised prompt', key=f'{pid}_draft_revision'):
            try:
                if not message.strip():
                    raise ValueError('Describe at least one change or something to keep.')
                interpreted = interpret_conversational_feedback(
                    message, base_prompt, prior_preferences=prior, target_duration=state['duration'])
                _apply_revision(project, interpreted['revised_prompt'], parent_id,
                                interpreted['structured_feedback'], interpreted['merged_preferences'],
                                interpreted['assistant_summary'], pages=pages)
            except ValueError as error:
                st.error(str(error))
        with st.expander('Structured feedback controls'):
            one, two, three = st.columns(3)
            intensity = one.selectbox('Intensity adjustment', INTENSITY_OPTIONS, key=f'{pid}_fb_intensity')
            pacing = two.selectbox('Pacing adjustment', PACING_OPTIONS, key=f'{pid}_fb_pacing')
            tone = three.selectbox('Tone adjustment', TONE_OPTIONS, key=f'{pid}_fb_tone')
            tags = st.multiselect('Refinement focus', REFINEMENT_TAGS, key=f'{pid}_fb_tags')
            keep = st.text_input('Keep from this version', key=f'{pid}_fb_keep')
            change = st.text_input('Specific change', key=f'{pid}_fb_change')
            exclude = st.text_input('Exclude / avoid', key=f'{pid}_fb_exclude')
            if st.button('Apply structured feedback', key=f'{pid}_apply_struct'):
                feedback = dict(intensity=intensity, pacing=pacing, tone=tone, tags=tags,
                                keep=keep, change=change, exclude=exclude)
                try:
                    if not has_actionable_feedback(feedback):
                        raise ValueError('Choose an adjustment or enter keep/change/exclude notes.')
                    prompt = build_revised_prompt(base_prompt, feedback, target_duration=state['duration'],
                                                  prior_preferences=prior)
                    _apply_revision(project, prompt, parent_id, feedback, merge_preferences(prior, feedback),
                                    'Revised prompt ready. Review it before generating.', pages=pages)
                except ValueError as error:
                    st.warning(str(error))
        st.download_button('Download iteration log', data=build_iteration_report(versions),
                           file_name='scenesound_iteration_log.md', mime='text/markdown', key=f'{pid}_iteration_log')


def saved_history_controls(project):
    """Open restored versions without re-generating or downloading all files."""
    versions=history(project)
    if not versions:
        return
    with st.expander('Saved version history', expanded=False):
        st.caption('Prompts, feedback and version details reopen with this project. Open a saved recording to play, revise or compare it.')
        by_id={row['version_id']:row for row in versions}
        key=f"{project['id']}_open_history"
        if st.session_state.get(key) not in by_id:
            st.session_state[key]=versions[-1]['version_id']
        identity=st.selectbox('Version to open',list(reversed(by_id)),key=key,
                              format_func=lambda item:f"v{by_id[item]['version']} · {by_id[item].get('version_name') or by_id[item].get('mood') or 'Soundtrack'}")
        row=by_id[identity]
        if row.get('feedback'):
            st.caption('Revision request: '+row['feedback'])
        if st.button('Open this saved version',key=f"{project['id']}_load_history_audio"):
            try:
                from cloud_storage import load_media,list_media
                from firebase_backend import BackendError
                from mvp.generation_jobs import get_attempt
                session=st.session_state['firebase_session']
                media_id=row.get('id')
                if not media_id and row.get('attempt_id'):
                    media_id=get_attempt(session,project['id'],row['attempt_id']).get('media_id')
                if not media_id:
                    matches=list_media(session,project['id'],kind='audio',limit=100)
                    media_id=next((item['id'] for item in matches if item.get('generation_id')==row.get('generation_id') and row.get('generation_id')),None)
                if not media_id:
                    raise BackendError('This version has no privately saved recording. Its prompt and feedback are still available for revision.')
                saved=load_media(session,project['id'],media_id)
                result={**row,**saved,'version_id':identity}
                if row.get('signature'): result['signature']=tuple(row['signature'])
                st.session_state['audio_result']=result
                st.session_state['studio_selected_audio']=result
                row.update(data=saved['data'],id=media_id)
                st.rerun()
            except BackendError as error:
                st.error(str(error))
