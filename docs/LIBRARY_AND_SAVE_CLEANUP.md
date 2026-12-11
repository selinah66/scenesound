# Project library, version history and save-control cleanup

## Consistent sidebar

On all five private studio pages, Project library and Version history appear once, in the same order in the sidebar. Both remain visible as collapsed sections when empty, with a short explanation. Home remains the public sign-in/project-selection page.

- **Project library** opens stored audio/video files for playback, editing and download.
- **Version history** opens previous generated versions and their prompts/revision details. Open version takes the user to Review & generate with that recording selected.
- The duplicate history section on Generate has been removed.

On a phone, open the Streamlit sidebar to reach both sections.

## Save controls

Repeated per-file Saved automatically captions and the extra comparison-preference confirmation are removed. The single sidebar Changes saved · project details indicator remains. File-save failures remain visible next to the affected media; project-save failures and retry/reload controls remain in the sidebar. Successful metadata saving does not hide a media-save error.

The media saver shows temporary Saving to your project progress when a save takes time. Automatic saving and idempotent retry behavior are unchanged.

- **Create version** renders a completed editor mix and automatically saves its audio.
- **Keep alternative take** retains a separate editing option during the current visit. It does not render/persist a complete audio file.
- Editor naming dialogs use **Create version**, **Keep alternative take**, **Apply name** or **Create mood bin** as appropriate.
- Audio/video downloads remain available.

Unfinished editable timelines and temporary alternative takes still do not survive every reload/logout. Create a completed version or download/export finished audio before leaving.

## Backup & restore

The Advanced / Backup & restore panel has been removed from Home and the studio sidebar. It is optional for opening existing online projects and saving files, so it is not required in the normal user flow. Its backend helpers are retained for developer use; this update does not delete or alter existing projects/files.

Save-conflict messages no longer direct users to the removed panel. They retain an explicit confirmation before discarding a local draft and loading the newer saved project. Keep a copy of local prompt text and download completed audio before choosing that reload when needed.

The optional user ZIP tool was not a substitute for an operational cloud backup strategy. Hiding it makes no new claim about Firestore/Storage disaster recovery.

## Included fixes and compatibility

This update builds on the latest merged source and retains the comparison duplicate-record fix, the editor's A/B snapshot player, prepared-download previews, mobile styling and generation status-check lease. No dependency, secret, database migration or new model request is required.

Copy the update contents into the current repository root beside app.py, merging matching folders and replacing matching files. Preserve Git history and private secrets. Complete changed code folders are included to avoid missing companion modules/assets.

## Verification

116 offline unit tests passed. The five new sidebar/cleanup tests check consistent placement across all studio pages, private-library exclusion on public Home, history navigation, quiet autosave success and retained failure retries. The former backup UI tests now assert the panel is absent while its developer helper remains separate. All six comparison duplicate regressions remain included.

43 source/asset/media-tool readiness checks passed. Merge-dependency validation, JavaScript syntax, browser-session event checks and audio-player event checks passed. The editor HTML IDs match the shipped JavaScript references, including the contextual dialog submit label.

Real Streamlit/Firebase/mobile browser acceptance remains required. The full SDK/pytest/emulator suite was not run here. No real credentials or paid generation were used.

```bash
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py test_backup_rendering.py test_home_flow.py test_media_autosave.py test_comparison_duplicates.py test_library_sidebar.py
python tools/check_project.py
python check_merge_dependencies.py
python -m streamlit run app.py
```

## Browser acceptance using existing media

1. Open a project and visit Describe scene, Review & generate, Video preview & export, Editor and Compare. Project library and Version history should stay together in the sidebar, each appearing once.
2. Open a history version from Preview or Editor. It should open Review & generate and make the old recording available without a new generation.
3. Create a completed editor version, keep an alternative take, and rename an item. Check that each dialog action has an accurate label and the newer editor A/B/download controls still work.
4. Check that Advanced / Backup & restore is absent on Home and private pages.
5. Confirm that downloads and project-save retry controls remain available. If a genuine file-save failure occurs, the local recording should remain playable/downloadable and its retry action should remain visible.
