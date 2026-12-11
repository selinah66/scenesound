> **Historical checkpoint.** This document records an earlier implementation/handoff. Use [current setup](../docs/RELEASE_SETUP.md), the [main README](../README.md) and [documentation index](../README.md) for the integrated final app. Historical test reports below are not current acceptance evidence.

# Member 5 · Generation, usage and preview handoff

The Streamlit entry point is `app.py`. Firebase setup and the owner/admin permission contract are in [Selina's backend handoff](../docs/RELEASE_SETUP.md).

## Jamie and Cici · Submitting and revising

`generation_ui.generation_controls(project, prompt, duration, signature, *, parent_version_id=None, feedback="")` is the integrated studio control. Pass the exact reviewed prompt, requested seconds, and scene/mood/type/duration signature. For a revision, pass the selected saved version ID and the user's feedback. The current MVP form creates standalone takes.

For a custom interface:

1. Call `mvp.generation_jobs.read_job(session, project_id)` when opening the project. Keep the snapshot's `update_time` with the rendered Generate or Check control (`None` for a new slot). Bind the action to the attempt shown on screen.
2. On an explicit Generate, call `submit(session, project_id, expected_time, prompt, duration, signature, api_key, parent_version_id=..., feedback=...)`. Supply the key server-side. Reread the job after the call. Two stale clicks cannot reserve two attempts.
3. For a pending job, call `check(session, project_id, expected_time, api_key)`. A pending result returns `None`. A completed result returns MP3 bytes and sets `media_id` on the saved attempt. Opening an existing job, checking, downloading and previewing never submit another generation.
4. After a refresh the existing login flow may ask for credentials again. Open the same project to resume. Use **Open completed audio** or **Saved project files** for a saved track.

| Status | What the UI should offer |
| --- | --- |
| submitting | Refresh the saved job. The provider ID has not yet been confirmed. |
| pending | Check the existing provider ID. Transient check errors can be retried. |
| ready | Open the private audio by media ID. |
| failed | Show the saved error. Check the available allowance before an intentional new attempt. |
| uncertain | Explain that the provider may have accepted the request. Require explicit dismissal before another attempt. |
| dismissed | Allow an intentional new attempt if allowance remains. Dismissal does not cancel a provider job. |

A process crash after provider acceptance but before its ID reaches Firestore can leave an untraceable submission. The reservation remains in place. After two minutes the submitting state permits explicit dismissal. There is no automatic repeat POST.

## Selina and Lana · Records and media

- `projects/{project_id}/generation/current` stores the active or most recent attempt. One project can have one active generation.
- `generation_attempts/{attempt_id}` keeps the request, verified owner ID, project ID, provider ID, state, charge flag, UTC day, feedback, parent version and completed media ID. Use `get_attempt(session, project_id, attempt_id)` for owner-checked access. Existing pre-quota jobs can finish without a retroactive charge.
- `generation_daily_usage/{day}_{hashed_uid}` counts slots used across the user's projects. Each attempt identifies its associated project. A Firestore transaction reserves the daily slot and creates the attempt together. Slot updates, attempt updates and any refund commit together.
- `projects/{project_id}/preview_cache/{key}` maps the exact source video, rendered audio bytes, mix settings and renderer version to a private media ID. Feed Lana's final edited mix bytes to the preview control. Changing audio, footage or output settings builds a new MP4. Concurrent builders share a six-minute reservation. If the private save fails after rendering, the local player and download remain available.
- Existing private `save_audio`, `save_video` and `load_media` functions handle the files. Opening or generating media requires an owned project. Admin status grants reporting access only.

## Allowance and admin dashboard

Configure `SCENESOUND_DAILY_GENERATION_LIMIT` as an environment variable or a top-level Streamlit secret. The environment variable wins. Daily generation is unlimited by default. Omit the limit or set it to `"unlimited"`. A positive integer sets an optional cap per user per UTC calendar day. Zero disables new submissions while existing jobs remain retrievable. The team can change the allowance without editing code.

A confirmed submission rejection releases the slot. Accepted jobs, ambiguous submissions, and accepted jobs whose results later expire continue to count. Status checks, bundled demos, cache hits and downloads consume zero slots. These counters measure app usage rather than provider billing.

Signed-in admins open **Show generation dashboard** in the sidebar. `mvp.generation_usage.admin_report(session)` calls `require_admin(session)` before reading cross-project activity. It returns today's usage, active jobs and the 50 most recently updated attempts. Reports contain operational identifiers and short issue categories. Private prompts, files and login credentials are excluded.

## Beamlak · Reproducing the checks

Run the normal app with `python -m streamlit run app.py`. Use a dedicated test project. Live verification requires the Firebase settings in Selina's handoff, a funded Stability key, and separate client and app-admin roles.

For offline provider tests and Selina's backend tests:

```sh
python -m unittest discover -s tests -v
python -m unittest -v test_firebase_backend.py
```

For the full integration suite, start the Firebase Auth, Firestore and Storage emulators for project `demo-scenesound`. Put FFmpeg and FFprobe on PATH. Set these endpoints to the ports your emulators actually use. The tests require loopback addresses and create disposable accounts and projects.

```sh
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 \
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 \
STORAGE_EMULATOR_HOST=http://127.0.0.1:9199 \
python -m unittest discover -s tests -v
```

With emulators absent, integration tests are skipped. The complete suite uses simulated Stability responses and actual local Firebase SDK calls and FFmpeg rendering. For the deployed acceptance check, use a short authorized live generation, refresh, reopen the project, retrieve the same job, and play its downloaded MP3. Build the same video preview twice, change the mix, and check that the new MP4 sounds different. Verify the client cannot see another user's media or dashboard and an app admin can see the attempt.

## Verification before branch publication · December 9, 2026

All 14 backend permission tests and all 25 provider and integration tests passed locally. The integration run used disposable projects in Firebase Auth, Firestore and Storage emulators, simulated Stable Audio responses, and FFmpeg. The client was denied dashboard access, an admin saw operational data, and demoting the admin removed access. Separate checks covered cross-project media isolation, duplicate submission, recovery, quota contention, refunds and preview cache reuse.

The remaining release check is on the team's hosted URL with designated client and admin accounts. Record the URL, date, browser and results for allow/deny, role demotion and private-media playback with the deployment owner. Sample media suffices for the permission checks. A real provider generation from this branch also remains unverified.
