"""Quiet autosave status, contextual recovery, and optional project backups."""
import streamlit as st
from download_ui import download_file

from firebase_backend import BackendError
from project_state import capture, sync
from project_backup import export_project, restore_project


def _save_error(error):
    """Keep the draft available; never reload or discard after a failed save."""
    st.session_state['_workspace_save_error'] = str(error)
    st.session_state['_workspace_save_conflict'] = bool(getattr(error, 'is_conflict', False))
    st.session_state.pop('_workspace_saved_project', None)


def _reload_saved_project():
    """Reload only after explicit confirmation in the conflict controls."""
    keep = {
        key: st.session_state[key]
        for key in ('firebase_session', 'firebase_user_id', 'active_project_id')
        if key in st.session_state
    }
    st.session_state.clear()
    st.session_state.update(keep)
    st.rerun()


def show_project_tools(project):
    """Render after this run's autosave, so the status reflects its outcome."""
    pid = project['id']
    error = st.session_state.get('_workspace_save_error')
    if not error:
        if st.session_state.get('_workspace_saved_project') == pid:
            st.caption('✓ Changes saved · project details')
        return

    st.warning('Your latest project changes have not been saved.')
    st.caption(error)
    if st.session_state.get('_workspace_save_conflict'):
        st.caption(
            'Another browser saved a newer version. Copy your current prompt or '
            'download completed audio before reloading if you want to keep your local work.'
        )
        discard = st.checkbox(
            'Discard my local draft and load the saved project',
            key=f'confirm_reload_project_{pid}',
        )
        if st.button('Reload saved project', disabled=not discard, key=f'reload_project_{pid}'):
            _reload_saved_project()
        return

    if st.button('Retry saving', key=f'retry_project_save_{pid}'):
        try:
            if st.session_state.get('_workspace_loaded') != pid:
                raise BackendError('Reopen this project before retrying its save.')
            sync(st.session_state, pid)
        except BackendError as save_error:
            _save_error(save_error)
        except Exception:
            _save_error(BackendError('Saving could not be confirmed. Your local draft is still available.'))
        else:
            st.session_state.pop('_workspace_save_error', None)
            st.session_state.pop('_workspace_save_conflict', None)
            st.session_state['_workspace_saved_project'] = pid
        st.rerun()


def _backup_controls(session, project_id):
    st.caption(
        'Download a ZIP with your current project details and files already saved '
        'to this project. Unsaved uploads and unfinished editor changes are excluded.'
    )
    if st.button('Prepare backup', key='prepare_project_backup'):
        try:
            with st.spinner('Preparing your saved files…'):
                data = export_project(
                    session, project_id,
                    workspace=capture(st.session_state, project_id),
                )
            st.session_state['_prepared_backup'] = {'project_id': project_id, 'data': data}
        except BackendError as error:
            st.error(str(error))
        except Exception:
            st.error('Backup preparation could not finish. Retry or use a smaller project.')
    backup = st.session_state.get('_prepared_backup')
    if backup and backup['project_id'] == project_id:
        download_file(
            st, 'Download backup ZIP', backup['data'],
            file_name='scenesound_project_backup.zip', mime='application/zip',
            key='download_project_backup', identity=project_id,
        )
        st.caption(
            'This copy reflects the project when you prepared it. '
            'Prepare it again after changes. Keep its private prompts and media secure.'
        )


def _restore_controls(session):
    st.caption(
        'Import a SceneSound backup ZIP into a new project. '
        'To reopen an existing online project, use Choose a project above.'
    )
    upload = st.file_uploader('Backup ZIP', type=['zip'], key='restore_project_zip')
    confirmed = st.checkbox('Create a new project from this ZIP', key='confirm_project_restore')
    if not st.button(
        'Import backup', disabled=upload is None or not confirmed,
        key='restore_project_button',
    ):
        return
    try:
        with st.spinner('Checking and restoring your project…'):
            project_id = restore_project(session, upload.getvalue())
    except BackendError as error:
        st.error(str(error))
        return
    except Exception:
        st.error('Import could not finish. Check your project list before retrying.')
        return
    # Activation is separate: a successful import should not be presented as a
    # failed import if the previous draft cannot be saved before switching.
    try:
        from firebase_ui import _activate_project
        _activate_project(project_id)
    except Exception:
        st.warning(
            'The backup was imported, but the new project could not be opened. '
            'Resolve any current save issue, then choose the restored project from the list.'
        )


def show_restore_tools(session):
    """Single Advanced section shared by export and import; legacy entry point."""
    with st.container(border=True):
        st.markdown('**Advanced project tools**')
        st.caption('Download a copy of your project or restore a backup ZIP.')
        with st.expander('Backup & restore', expanded=False):
            project_id = st.session_state.get('active_project_id')
            if project_id and st.session_state.get('_workspace_loaded') == project_id:
                _backup_controls(session, project_id)
            else:
                st.caption('Open a project to download its backup.')
            st.divider()
            _restore_controls(session)
