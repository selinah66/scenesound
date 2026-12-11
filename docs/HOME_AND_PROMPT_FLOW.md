# Home onboarding and Step-2 prompt editing

## User experience

- Home shows Sign in/Create account directly on the page. The public feature overview and prerecorded example remain available.
- Once verified, the same page shows Open a project and Create a project. Either action opens Step 1.
- Private studio pages have a compact account sidebar with Open / create project, which returns to Home. Project library and Version history share the studio sidebar. The later LIBRARY_AND_SAVE_CLEANUP.md update removes the optional backup panel from the UI.
- Create prompt or Update prompt on Step 1 immediately opens Step 2. The prompt editor and its old continuation button were removed from Step 1.
- Step 2 always exposes the editable prompt above the existing explicit generation controls. Editing a completed recording's prompt or drafting a revision also opens Step 2.
- Creating/reviewing/editing a prompt does not start an audio generation.

## Login across reloads

`browser_session.py` and the two files in `browser_session_frontend/` implement a small Streamlit component using the same v1 component protocol as the existing editor. It stores the existing short-lived Firebase ID token, revocable server-session handle and optional selected-project ID in this tab's browser session storage. No password, refresh token, service-account credential or Stability API key is stored by this bridge.

A reload restores the candidate credentials. The server still verifies Firebase identity and the revocable session record before account/project data is read, and project ownership is rechecked before private operations. Browser data is never accepted as an admin role or verified user ID. A matching command acknowledgement prevents a late read response from undoing logout or switching to a previous account.

This preserves login across a same-tab reload while the existing session is valid. It does not extend Firebase token lifetime or provide multi-day authentication. Closing the tab clears the browser session copy. Expired login, blocked storage or a component that cannot load may require sign-in. Home offers Use sign-in form as a fallback if restoration cannot finish.

Logout invalidates the app's server-session record, clears private in-memory work and queues removal of the browser record. If storage is unavailable, the current authenticated visit can continue, but reload persistence cannot be promised. Unsaved editor arrangements/uploads are not restored by the login bridge.

There are no new Python dependencies, secrets, model APIs or paid requests for these changes. Keep the frontend files next to the root browser_session.py. Do not put tokens in URLs or public source.

## Local acceptance without a new generation

1. Open Home in a normal browser tab. Verify the Sign in/Create account form is on the page.
2. Sign in. Verify Open/Create project appears on that page without opening the sidebar.
3. Open/create a project. Verify Step 1 opens.
4. Reload the page in the same tab before the Firebase session expires. Verify you stay signed in and the owned project can load.
5. Choose Create prompt or Update prompt. Verify Step 2 opens, with the prompt editable there and no automatic audio request.
6. Edit its text and leave/reopen the page to check project persistence.
7. For existing completed audio, use Edit prompt & make another version or draft written revision feedback. Verify the editor is on Step 2 and the old audio remains available.
8. Sign out, reload and verify the sign-in form appears rather than a restored private account.
9. Check the same workflow on a phone. Private/incognito browser storage restrictions may differ.

## Verification performed

91 offline unit checks passed, including 21 new Home/session/prompt-flow checks and the earlier 70 release/backup checks. Node checks execute the actual session bridge in fresh frame contexts with shared tab storage to simulate write/reload/clear. They also cover corrupt/denied storage, repeated commands and messages from the wrong source. The original Home-flow snapshot checked 40 required source/asset/media-tool conditions. The combined reviewer update adds playback/autosave checks; see REVIEWER_UPDATE.md.

These are boundary simulations and local media checks, not an end-to-end hosted Streamlit/Firebase/mobile-browser test. Installing the real Streamlit/SDK test stack and launching local Chromium were unavailable in the authoring environment. No real credentials or paid generation were used.

```bash
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py test_backup_rendering.py test_home_flow.py
node tools/check_browser_session.js
python tools/check_project.py
python check_merge_dependencies.py
```

References: [Streamlit Session State lifetime](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), [Streamlit component protocol](https://docs.streamlit.io/develop/concepts/custom-components/components-v1/intro).
