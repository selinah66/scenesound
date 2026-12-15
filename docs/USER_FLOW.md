# SceneSound user flow

SceneSound keeps the main workflow to three steps: **describe a scene → review the prompt and generate audio → combine audio with video and export**. Soundtrack editing and version comparison are optional. Home handles sign-in and project selection; the studio sidebar keeps Project library and Version history together.

This guide consolidates the Home/prompt-flow, reviewer-update, and library/save-cleanup notes. It describes the documented interface and persistence boundaries, not a new verification of the deployed website. Use [release setup](RELEASE_SETUP.md) for installation and configuration, [release verification](RELEASE_VERIFICATION.md) for test commands, and [acceptance results](ACCEPTANCE_RESULTS.md) for actual browser outcomes.

## Home: sign in and open a project

1. Open Home. The public feature overview and prerecorded example remain available.
2. Choose **Sign in** or **Create account** in the account area on the page. Creating an account sends a Firebase verification email; verify your email address from that link before signing in (use **Resend verification email** or **I've verified my email** on Home if needed).
3. After verified sign-in, use **Open a project** or **Create a project** on the same page.
4. Opening or creating a project takes you to Step 1. The studio's **Open / create project** control returns to Home when you need another project.

Private account, project, and media operations require server-side authorization. Switching projects does not transfer the previous project's private recordings or local editing work to the next one.

## Step 1: describe the scene

Enter the scene description, mood, sound type, and requested duration. Use relevant text references when helpful, and preserve any sounds or content the request should exclude. The written description guides the sound; the video is not automatically analyzed.

Choose **Create prompt** or **Update prompt** to open Step 2. Prompt review and editing happen there, so there is no second prompt editor or extra continuation action beneath the Step-1 form. Creating a prompt does not submit an audio generation.

## Step 2: review, generate, or revise audio

Review and edit the prompt before choosing **Generate audio**. Alternatively, use existing project audio or upload a saved soundtrack without requesting a new generation.

While a request is pending, check that same job rather than starting another. The last completed recording remains available. Completed generated recordings and their generation/revision details are saved privately by the generation pipeline.

To make another version, use the optional revision controls to describe what should stay or change. Review the revised prompt on Step 2, then explicitly generate another take. Editing a prompt or preparing revision feedback does not alter the earlier recording or generate new audio by itself.

The playback controls provide play/pause, seeking, elapsed and total time, mute, and readable errors. Playback progress follows the audio's actual elapsed time, rather than the amount buffered. The intended initial position is 0:00; replay resets to the beginning. Black elapsed progress against a light grey track should remain consistent on first play and replay. Verify this behavior in the browser used for the demo.

Playback uses a bounded WAV conversion where needed; audio downloads retain the source recording. See [Generation, recovery & media limits](../README.md#generation-recovery--media-limits) for request statuses, limits, and recovery behavior.

## Step 3: combine audio with video and export

Upload a video, select the example footage, or reopen saved footage. Choose a soundtrack and the available mix settings, then explicitly combine the audio and video to create a playable MP4 preview. Download the finished video or the soundtrack alone.

Source-video playback is separate from the finished soundtrack preview. Audio-only downloads retain the source recording; video mix settings apply to the rendered video. Building a preview reuses existing sound and does not request another audio generation. See [Generation, recovery & media limits](../README.md#generation-recovery--media-limits) for duration, mix, and cache behavior.

## Optional: edit a soundtrack

Use Editor for trims, fades, volume, layers, takes, and mood organization. The editor's completed-mix A/B playback and prepared-download previews remain available.

- **Create version** renders a completed audio mix and automatically saves its WAV. No separate Save WAV action is required.
- **Keep alternative take** retains an editing option during the current visit. It does not render or persist a complete audio file.
- Naming actions use labels appropriate to the task, such as **Apply name** or **Create mood bin**.
- Download completed audio or combine it with footage for a video export.

An unfinished timeline and temporary alternative takes remain browser/session work. Creating a completed version saves the rendered sound, not the full editable multitrack arrangement or every undo, drag, and playback action. Render or download important work before reloading, signing out, or switching projects.

## Optional: compare versions

Use **Soundtracks to compare (choose 2–4)** to select alternatives. Project soundtrack metadata loads automatically; only selected saved recordings are downloaded, up to four. Recordings created during the current visit are included without becoming duplicate options merely because autosave assigns a saved ID.

A mood filter appears when multiple moods are available. **Upload other soundtracks (optional)** is for external files, not versions already generated in the project. When only one soundtrack exists, add or generate a second before comparing.

Choose **Combine soundtracks with video** to build previews using the same video segment. Switch soundtracks to compare the same scene moment, choose a preferred version, and download its audio or video. Version names, the preferred choice, and the selected rendered comparison video save automatically. Unselected comparison renders remain temporary.

## Project library and Version history

Both sections appear once, in the same order, in the sidebar on all five private studio pages. They remain available as collapsed sections when empty. On a phone, open the sidebar to reach them.

| Section | Purpose |
| --- | --- |
| **Project library** | Open stored audio/video files for playback, editing, and download. |
| **Version history** | Reopen previous generated recordings with their prompts and revision details. Opening a version routes to Step 2 with that recording selected. |

Home remains the account and project-selection page. A second history panel on Generate is unnecessary.

## What saves automatically

| Work | Persistence |
| --- | --- |
| Scene, mood, duration, and reviewed prompt | Saved with submitted project-state changes. |
| Generated audio and generation/revision details | Saved privately by the durable generation pipeline. |
| Audio uploaded on Generate or Compare | Saved to the current private project. |
| Source video selected on Preview & export | Saved privately; its media ID is stored with project details. |
| Completed editor mix | Create version renders and automatically saves the audio. |
| Names edited in Compare | Saved as version details. |
| Preferred comparison soundtrack and name | Saved with the project choice. |
| Main combined video | Saved through the private preview cache, with fallback autosave when needed. |
| Selected comparison video | Saved automatically; other comparison renders remain temporary. |
| Editor mood organization | Saved through the project library. |
| Unfinished timeline or temporary alternative take | Temporary; create a completed version or download finished audio before leaving. |

Automatic saving is not a guarantee that every keystroke or browser-only action has been persisted. Wait for submitted changes to finish and check for errors before leaving.

### Saving progress, errors, and conflicts

The sidebar's **Changes saved · project details** indicator covers project metadata. It does not prove that every media file saved successfully. Repeated per-file success captions and comparison-choice confirmations are omitted to keep the page quiet.

File-save progress appears when saving takes time. A failed save stays visible beside the affected media, and project-save errors remain in the sidebar. Failed media saves are not marked complete and are not repeatedly retried by unrelated page interactions. Use the provided retry action; the completed local file remains playable/downloadable during the current session.

Confirmed saves are reused per project and content/details change to avoid redundant writes. If a newer saved project conflicts with a local draft, review the warning before confirming a reload that discards the draft. Copy important prompt text and download completed audio first. Do not regenerate audio simply to retry a failed storage save.

## Login across reloads and logout

The browser-session bridge stores the existing short-lived Firebase ID token, revocable server-session handle, and optional selected-project ID in this tab's session storage. It does not store passwords, refresh tokens, service-account credentials, or the Stability API key.

A same-tab reload can restore candidate credentials while the session remains valid. The server still verifies Firebase identity and the revocable session record before reading account/project data, and checks project ownership before private operations. Browser data does not establish an admin role or verified user ID. Command acknowledgements prevent late restoration messages from undoing logout or restoring a previous account.

This does not extend the Firebase token lifetime or promise multi-day sign-in. Expired credentials, unavailable storage, or a component that fails to load may require signing in again. Use **Use sign-in form** when restoration cannot finish. Do not rely on a new or reopened tab retaining the login. The login bridge does not restore unfinished editor arrangements or unsaved media.

Logout invalidates the app's server-session record, clears private in-memory work, and queues removal of the browser record. If browser storage is blocked, the current authenticated visit can continue, but reload persistence is not assured.

Developer note: retain `browser_session.py` and its companion `browser_session_frontend/` assets. Never place tokens in URLs or public source. For deployments requiring `HttpOnly` + `Secure` session cookies behind a reverse proxy, see [HttpOnly + Secure cookie authentication](HTTPONLY_COOKIE_AUTH.md).

## Generation costs and backup boundaries

Only an explicit **Generate audio** or **Generate next version** action starts a new paid audio-generation request. Prompt drafting, playback, uploading/saving files, renaming a version, selecting a favorite, comparing existing soundtracks, and combining audio with video do not generate new audio. Storage, transfer, and rendering still use hosting/Firebase resources.

The Advanced / Backup & restore panel is absent from Home and the studio sidebar. Existing online projects open through the normal project controls. Backend ZIP helpers remain for developer use; removing the panel does not delete stored projects or establish an operational cloud-backup or disaster-recovery strategy.

## Browser acceptance checklist

Use permitted test accounts and existing media for these checks. Record the deployed revision, device/browser, date, and actual outcomes in [acceptance results](ACCEPTANCE_RESULTS.md). Mark a real provider generation separately; no new generation is needed for most checks below.

1. On signed-out Home, confirm Sign in and Create account are visible. After verified sign-in, confirm Open/Create project appears on the page and either action opens Step 1.
2. Reload the same tab while the session is valid. Confirm the owned project can reopen. Sign out, reload, and confirm the private session is not restored.
3. Create/update a prompt on Step 1. Confirm Step 2 opens, the prompt remains editable, and no generation begins automatically. Reopen the project to check saved text.
4. Play an existing recording on Step 2. Check initial 0:00, seeking, pause, replay, and consistent progress contrast on desktop and phone.
5. Prepare a revision. Confirm the prompt changes only through the intended action, retains the original exclusions, and leaves earlier audio available.
6. Upload audio, wait for saving, and reopen the project. Confirm it appears in Project library and Compare without extra Load/Add steps.
7. Select footage, wait for saving, reload, and reopen the saved video. Combine it with audio and inspect the downloaded MP4 outside the app.
8. Compare two versions against the same video. Rename a version and choose a favorite; reopen the project to verify persistence.
9. Create a completed editor version and verify it remains playable/downloadable and appears in the project. Do not treat a temporary alternative take as a saved completed mix.
10. Visit all five private studio pages. Confirm Project library and Version history each appear once in the same sidebar order. Opening history should route to Step 2. Confirm the backup panel is absent.
11. If saving genuinely fails, retain/download the result and retry saving after recovery. Check that unrelated interactions do not repeat the failed write or submit another generation. Confirm private library content is absent from signed-out Home.

Source, mock-UI, JavaScript event, and local-media checks do not replace hosted Streamlit/Firebase/browser acceptance. This consolidation did not run new application tests or paid requests. See [release verification](RELEASE_VERIFICATION.md) and [known limitations](../README.md#known-limitations) for scope.
