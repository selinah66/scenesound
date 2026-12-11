# Reviewer update: onboarding, playback, comparison and saving

## Included changes

This update includes the preceding Home/login/project and two-step prompt workflow changes. Home shows the account form directly; after sign-in it shows Open/Create project. A valid short-lived login can be restored after same-tab reload. Step 1 Create/Update prompt opens Step 2, where prompt editing is always available before the explicit Generate action.

### Audio playback

`audio_playback.py` now uses a small HTML/JavaScript transport. Its range has an explicit zero value at initial render and media metadata load. Elapsed progress comes only from `audio.currentTime`, not download/buffer progress. The elapsed segment and thumb are black against a light grey remaining track, with the same colors on first play and replay. Replay resets to zero. The player includes play/pause, seeking, elapsed/total time, mute and readable errors. Original downloads retain the source recording; playback still uses the existing bounded WAV conversion.

This is an implementation for the reported Generate-page player issue, not a claim that the original browser-specific symptom was reproduced locally.

### Comparison

The old Add versions / Load project soundtracks / Saved audio to compare / Add saved versions sequence is replaced by one **Soundtracks to compare (choose 2–4)** picker. Saved project metadata loads automatically. Only selected saved audio files are downloaded, up to four. Existing recordings in this visit are included, and a track does not become a duplicate just because autosave gives it a saved ID. A mood filter appears only when multiple moods exist.

**Upload other soundtracks (optional)** remains for files made outside SceneSound. It is not needed for versions already generated in the project. If just one soundtrack exists, the page explains how to add a second.

**Combine soundtracks with video** replaces Build comparison previews. The explanation explicitly says that each selected soundtrack is combined with the same video segment. The switching player and video/audio downloads remain.

## What saves automatically

| Work | Behavior |
| --- | --- |
| Scene, mood, duration and reviewed prompt | Existing project-state autosave on submitted Streamlit changes. |
| Generated recordings and generation/revision details | Existing durable generation pipeline saves them privately. |
| Audio uploaded on Generate or Compare | Automatically saves the imported file to the current private project. |
| Source video selected on Video preview & export | Automatically saves privately and stores its media ID with project details. |
| Completed edited mix | **Create version** renders a completed WAV and saves it automatically. No separate Save WAV step. |
| Names edited in Compare | Automatically updates the saved version details. |
| Selected comparison favorite | Automatically saves the preferred soundtrack and name. |
| Main combined video | Existing private preview-cache save; fallback autosave if cache persistence fails. |
| Selected comparison video preview | Automatically saves the selected rendered video. Unselected comparison renders remain temporary. |
| Editor mood organization | Existing project-library persistence. |
| An unfinished timeline / temporary trimmed take | Still temporary. Create a completed version to preserve the rendered sound. This update does not persist the full editable arrangement or every undo/drag/play action. |

The media autosave helper caches confirmed saves per project and content/details change. Failed saves are not marked saved and do not loop on unrelated reruns; a retry action appears. Local completed files stay available for playback/download when saving fails. Project ownership and backend file limits remain enforced. These changes do not make private media public or submit new AI requests.

Only Generate audio / Generate next version starts a paid generation. Playback, upload saving, changing a name, selecting a favorite and combining existing media do not start audio generation. File storage and transfer continue to use the team's Firebase services.

## Checks performed

- 105 offline unit tests passed, including the existing 91 Home/release/backup tests and 14 new autosave/comparison/editor boundary tests.
- 43 source, asset, syntax and media-tool readiness checks passed.
- Merge-dependency checks passed.
- Node runs the shipped audio-player JavaScript with simulated media/DOM events: initial zero with 20% buffered, real elapsed progress, late metadata, seek, end/replay, mute and errors.
- The shipped browser-session JavaScript still passes read/write/reload/logout, blocked/corrupt storage, command deduplication and message-source checks.

These checks do not replace a hosted browser acceptance test. The real Streamlit/Firebase SDK test stack and Chromium are unavailable in this authoring environment, so the broader pytest/AppTest suite and hosted playback were not run. No credentials or paid generations were used.

```bash
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py test_backup_rendering.py test_home_flow.py test_media_autosave.py
node tools/check_browser_session.js
node tools/check_audio_player.js
python tools/check_project.py
python check_merge_dependencies.py
```

## Browser acceptance before the presentation — no new generation required

1. Apply all files, preserving local secrets. Open Home and test sign-in and project opening.
2. Open a saved generated recording on Step 2. Before touching Play, verify the bar and timer are at 0:00. Play, pause, seek and replay; check consistent black/grey contrast on desktop and phone.
3. Upload a small soundtrack on Step 2. Wait for saving to finish, check that no save-failure warning appears, then reopen the project and verify it appears in Project library and Compare.
4. Select source footage on Video preview & export, wait for saving to finish without a failure warning, then reload and use Reopen saved footage.
5. Open Compare: check that the soundtrack list appears without a Load/Add step. Select two versions and combine them with video. Play both at the same scene position.
6. Change a name and choose a favorite. Wait for saving to finish without an error, then reopen the project to check the saved name and preferred version.
7. Create a completed version in Editor. Check its audio remains downloadable and appears in saved project files. Unfinished timeline editing is still temporary.
8. If a save fails, retain/download the local result and test Retry saving file after the connection recovers. Do not generate again just to fix a storage save.

## Later UI cleanup

Project library and Version history now share the studio sidebar; repeated per-file autosave confirmations and the optional backup/import panel were removed. Failure warnings/retry remain. See LIBRARY_AND_SAVE_CLEANUP.md.
