> **Historical checkpoint.** This document records an earlier implementation/handoff. Use [current setup](RELEASE_SETUP.md), the [main README](../README.md) and [documentation index](README.md) for the integrated final app. Historical test reports below are not current acceptance evidence.

# Install the SceneSound page layout

This update is based on the latest uploaded `scenesound(1).zip`, including the
soundtrack editor and the working saved-version metadata changes.

## Apply the update

1. Start with a clean working tree and an updated main branch.
2. Create a branch: `git switch -c feature/studio-pages`.
3. Extract `SceneSound_pages_update.zip` and copy all its contents into the
   repository root, preserving `studio_pages/`, `ui/`, `editing_workspace/`
   and `docs/`. This is an overlay, not a complete standalone repository.
4. Keep the existing media, configuration, dependencies and private local secrets.
5. Run the checks and the app from the repository root:

   ```bash
   python -m unittest -v test_firebase_backend.py test_audio_metadata.py test_studio_pages.py
   python -m streamlit run app.py
   ```

There are no new dependencies. Use the existing `requirements.txt` and
`packages.txt`. The launch/deployment entry point remains `app.py`.

If teammates have changed any of these files after the uploaded ZIP, merge those
changes in the PR instead of overwriting them.

## Pages and shared controls

| Page | Contents |
| --- | --- |
| Scene & prompt | Footage upload, scene/mood/type/duration, optional reference retrieval and editable prompt. |
| Generate & preview | Explicit generation/status controls, sample audio, playback/download and the existing FFmpeg preview/mix settings. |
| Edit soundtrack | Existing track editor: trim, fades, mute/solo, volume, layers, take history, mood bins and mix exports. |
| Compare & export | The existing comparison tray/player, saved-track loading, selected-version downloads and preferred-project choice. |

The account, project selector and Saved project files remain in the shared sidebar.
Load a saved audio file there to make it available to the editor and comparison.
On a phone, use the top navigation and expand the sidebar for project/files.

The scene page's Examples and about expander retains the existing demonstrations.

## State and editing behavior

- Scene values, reviewed prompt and uploaded video bytes are kept in a project
  session model separate from the widgets. Visiting another page does not clear
  them. Changing a scene input intentionally invalidates the old prompt.
- The file uploader itself may look empty after returning to its page; the
  saved in-session footage remains displayed by name and can be replaced or
  removed explicitly.
- The entry point mounts the same editor component every run, inside a stable
  common container. CSS shows it only on Edit soundtrack. The browser receives
  an `active` flag and pauses hidden playback, retaining its timeline/takes.
  Keep this mount in the common frame when adding more pages.
- A saved editor mix is a WAV with the existing name/mood/parent details. It is
  also retained in session and added to comparison. Browser-only mix IDs are
  distinct from real private saved-media IDs.
- Save version in the editor keeps a mix in the browser session. Save WAV to
  project persists it privately. Add to comparison hands a completed mix to the
  comparison tray; Save choice to project there also persists the chosen audio.
- Logout, project switching, a full browser reload or opening the admin-only
  dashboard can end the browser's unsaved editor state. Save important mixes to
  the project or download them before those actions.
- Generation remains exclusive to the existing explicit Generate control on
  Generate & preview. Navigation, playback, editing and comparison do not submit
  a new generation.

## Changed and new files

| Existing file | Change |
| --- | --- |
| `app.py` | Common authenticated frame, four registered pages, shared file library and stable editor mount. |
| `ui/components.py` | Branding and four-step hero for the page layout; existing component call defaults remain available. |
| `ui/studio.css` | Small page-frame/branding style additions. |
| `comparison_ui.py` | Page heading changed to Compare & export. |
| `editing_workspace/__init__.py` | Active-page flag, edited-result retention and metadata-preserving private saves; corrected temporary-ID handling. |
| `editing_workspace/frontend/workspace.js` | Pauses playback when the edit page is hidden. |
| `editing_workspace/frontend/index.html` | Footage guidance points to Scene & prompt. |
| `README.md` | Documents navigation, editing, state, testing and known limits. |

New files: `studio_state.py`, `studio_pages/__init__.py`,
`studio_pages/scene.py`, `studio_pages/generate.py`, `studio_pages/edit.py`,
`studio_pages/compare.py`, `test_studio_pages.py`, and this guide.

Firebase authentication/ownership code, generation infrastructure, API keys,
provider calls and requirements have not been replaced by this layout change.

## Verify before presentation, without spending credits

1. Sign in, open a project and upload a short MP4 on Scene & prompt.
2. Build a prompt and add a recognizable edit to it.
3. Visit Generate & preview and confirm the exact prompt remains.
4. Load sample audio, build a short preview, then visit Edit soundtrack.
5. Change trim/volume and create a take. Visit Compare, then return to Edit;
   confirm the take/trim values remain and hidden playback has paused.
6. Save a mix version. Add it to comparison and compare it with another track.
7. Save WAV to project, sign out/in, reopen the project and verify the file name,
   mood and playable saved mix. The editable multitrack timeline is session-only.
8. Check the navigation, sidebar and editor at phone width on the hosted URL.
9. If you have an existing pending generation, reopen Generate & preview to
   check that same job. A fresh provider request is unnecessary for this test.

## Verification performed here

All **40 offline checks** passed: 14 authorization checks, 13 version-metadata
checks and 13 state/routing/editor-boundary checks. Python files passed syntax
checks and the editor JavaScript passed Node syntax checks.

The routing checks use a substitute Streamlit UI boundary. They validate the
actual page functions and shared data flow, but do not verify native Streamlit
rendering, browser iframe retention or a deployed login session. Streamlit and
Firebase SDK packages could not be installed in this environment, and a local
Chromium executable was unavailable. Run the real-app acceptance flow above.
No live Firebase request or paid audio generation was used for this update.

The implementation follows Streamlit's documented common entry-point approach:

- https://docs.streamlit.io/develop/api-reference/navigation/st.navigation
- https://docs.streamlit.io/develop/concepts/multipage-apps/widgets
