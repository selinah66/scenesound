"""Project save/recovery and portable-backup controls for authenticated owners."""
from datetime import datetime,timezone
import streamlit as st
from firebase_backend import BackendError
from project_state import capture, sync
from project_backup import export_project,restore_project


def show_project_tools(project):
    pid=project['id']
    with st.expander('Project save & backup'):
        st.caption('The scene, prompt, feedback preferences and version list save automatically. Save important audio/video to the project too.')
        if error:=st.session_state.get('_workspace_save_error'):
            st.warning(error)
        if st.button('Save project now',key='save_project_metadata'):
            try:
                sync(st.session_state,pid)
            except BackendError as error: st.error(str(error))
            else: st.success('Project details saved.')
        st.caption('A portable backup includes saved files and project details. Unsaved uploads and the live multitrack timeline are not included.')
        if st.button('Prepare project backup',key='prepare_project_backup'):
            try:
                with st.spinner('Preparing your saved files…'):
                    data=export_project(st.session_state['firebase_session'],pid,workspace=capture(st.session_state,pid))
                st.session_state['_prepared_backup']={'project_id':pid,'data':data}
            except BackendError as error: st.error(str(error))
            except Exception: st.error('Backup preparation could not finish. Retry or use a smaller project.')
        backup=st.session_state.get('_prepared_backup')
        if backup and backup['project_id']==pid:
            st.download_button('Download project backup',backup['data'],file_name='scenesound_project_backup.zip',mime='application/zip',key='download_project_backup')
            st.caption('This snapshot contains private media and prompts. Store the downloaded copy somewhere you control.')
        discard=st.checkbox('Discard local draft changes and reload saved project details',key='confirm_reload_project')
        if st.button('Reload saved project',disabled=not discard,key='reload_project_state'):
            keep={key:st.session_state[key] for key in ('firebase_session','firebase_user_id','active_project_id') if key in st.session_state}
            st.session_state.clear()
            st.session_state.update(keep)
            st.rerun()


def show_restore_tools(session):
    with st.expander('Restore a project backup'):
        st.caption('Restore into a new project in your account. Existing projects stay in place. This does not resume or submit AI jobs.')
        upload=st.file_uploader('SceneSound project ZIP',type=['zip'],key='restore_project_zip')
        confirmed=st.checkbox('Create a new project from this backup',key='confirm_project_restore')
        if st.button('Restore project',disabled=upload is None or not confirmed,key='restore_project_button'):
            try:
                with st.spinner('Checking and restoring your project…'):
                    pid=restore_project(session,upload.getvalue())
            except BackendError as error: st.error(str(error))
            except Exception: st.error('Restore could not finish. Check your project list before retrying.')
            else:
                from firebase_ui import _activate_project
                _activate_project(pid)
