# SceneSound backend: next tasks and team handoff

This guide covers accounts, app roles, project ownership, and saved media. The
team integrating the prototypes owns their combined feature interface. The
admin/usage teammate owns dashboard functions and generation limits.

On the Member 5 branch, generation jobs persist across sessions, daily generation limits are enforced, and admins can open a read-only generation dashboard. For the record schema, QA results, and outstanding live checks, see the [Member 5 handoff](docs/member-5-handoff.md). The checkpoint limitations below describe the original backend.

## 1. Install the admin permission guard

1. Replace the root `firebase_backend.py` with the updated file.
2. Put `admin_access_check.py` beside it. The existing `firebase_ui.py` must also
   be in that directory. Do not change the working SceneSound `app.py` for this test.
3. Optionally put the updated `test_firebase_backend.py` there to run regression
   checks. The script substitutes dependencies and makes no network requests:

   ```bash
   python -m unittest -v test_firebase_backend.py
   ```

There are 14 backend checks, including role forgery, allow/deny behavior, session
expiry, immediate role demotion, database-read failure, and private ownership.

`require_admin(session)` returns verified Firebase identity claims if the current
Firestore profile has the exact string role `admin`; otherwise it raises
`BackendError`. A failed role read also denies access.

`is_admin(session)` is useful for showing/hiding UI. The actual admin backend
operation must call `require_admin` before its privileged read/write. Hiding a
button alone does not enforce permissions.

## 2. Set up one app-admin test account

Use the existing Firebase project, `tac459-scenesound`:

1. Keep one test account as a regular client.
2. Sign into SceneSound once with the account you will designate as test admin.
   This creates its profile document if needed.
3. In Firebase Console, open **Authentication → Users** and copy that account's
   UID. Use the UID, not its email, as the profile document ID.
4. Open **Firestore Database → Data → profiles → that UID**.
5. Edit its existing `role` field to the string `admin` and save. Leave the client
   account's role as the string `client`.

Only a trusted project operator should assign roles in the console. Do not build
a profile form allowing users to submit their own role. In this architecture,
direct client Firestore access must remain restricted so clients cannot write
their own `profiles/{uid}.role` field.

These are **SceneSound application roles**. They do not grant Firebase Console
or Google Cloud IAM access. An application admin also does not automatically
bypass `get_project` or the private media ownership checks.

## 3. Verify both roles live

From the SceneSound folder with the existing virtual environment activated:

```bash
python -m streamlit run admin_access_check.py --server.port 8502
```

Open `http://localhost:8502`. It is a separate test page; the main app can keep
running on port 8501. This test page has its own Streamlit login session.

1. Sign in as the client and open one of its projects in the sidebar.
2. Click **Test admin access**. Expect **Admin access required.**
3. Log out. Sign in as the designated app admin and open one of its projects.
4. Click **Test admin access**. Expect **Admin access allowed.**
5. While the admin stays signed in, change that account's Firestore role back to
   `client`. Click the button again: access must now be denied. The guard rereads
   the role instead of trusting cached UI state.
6. Restore `admin` only for the intended admin demo account.

The test page verifies the guard only. It does not implement a dashboard, read
other people's files, generate audio, or change roles. Its existing login/project
sidebar still performs normal session and project operations.

## 4. Give the admin/usage teammate this contract

```python
from firebase_backend import BackendError, require_user, require_admin
```

- Call `require_user(session)` inside ordinary user backend operations. Use its
  returned `claims["uid"]` for identity; do not accept a user-supplied owner ID.
- Call `require_admin(session)` inside every admin-only backend function, before
  querying/changing protected data. Handle `BackendError` safely in the UI.
- Do not globally cache user-specific roles or authorization results.
- Do not expose the privileged database client as a generic browser-selectable
  query/write tool.
- Build per-user usage and limit records around the same verified UID and active
  project ID. Role labels are not provider billing permissions.
- Define the actual admin operation's permitted scope. Reuse the existing
  owner-only media functions for private media; the new guard does not grant a
  blanket media-access policy.

## Backend file map

| File | Purpose |
| --- | --- |
| `firebase_backend.py` | Login/session verification, profiles, role guard, and owned project records |
| `firebase_ui.py` | Login/logout, profile name editing, project selection, and local-state cleanup |
| `cloud_storage.py` | Owner-checked saving, listing, and retrieving media |
| `media_ui.py` | Save controls and saved-file playback/download panel |
| `scene_preview.py` | Prototype 3's local FFmpeg renderer |
| `video_preview_ui.py` | Uploaded-video inspection and generated/sample preview controls |
| `admin_access_check.py` | Optional local role-check page |

## Firestore and Storage map

| Location | Records |
| --- | --- |
| `profiles/{uid}` | `display_name`, `role`, `created_at` |
| `scenesound_sessions/{hashed_session_token}` | Verified `uid`, `expires_at`, `created_at` |
| `projects/{project_id}` | `owner_id`, `title`, `created_at` |
| `projects/{project_id}/media/{media_id}` | Filename, kind, MIME, prompt, source, duration when available, size, checksum, storage path, owner/project IDs, timestamp |
| Storage: `users/{uid}/projects/{project_id}/media/…` | Audio/video bytes; identity path segments are URL-encoded |

Files are stored in Cloud Storage; Firestore holds their records. Metadata is
not the media itself. The deterministic media ID prevents duplicate versions
when the exact same save is repeated. Changing the file/details creates a new ID.

## Configuration for the deployment owner

Required Python packages include `firebase-admin` and `requests`, plus the main
app's existing Streamlit/NLP dependencies. Keep the working full requirements.
The preview renderer requires FFmpeg and FFprobe on the server. For Streamlit
Community Cloud, the root `packages.txt` must include `ffmpeg`.

These are setting **names and placeholders only**. Fill real values privately
in local `.streamlit/secrets.toml` and the deployment host's secret settings:

```toml
STABILITY_API_KEY = "YOUR_STABILITY_KEY"

[firebase]
web_api_key = "YOUR_FIREBASE_WEB_API_KEY"
storage_bucket = "YOUR_EXACT_BUCKET_NAME_WITHOUT_GS_PREFIX"
service_account_json = '''PASTE_THE_ENTIRE_SERVICE_ACCOUNT_JSON_LOCALLY'''
```

Do not create a second `[firebase]` table or place settings inside the JSON
triple quotes. No actual password, key, service-account JSON, or token belongs in
the public repository, screenshots, README, or issue/PR text.

The selected Firebase project needs Email/Password Authentication, enabled
Firestore, and a configured private Storage bucket. Storage requires Blaze billing;
its charges are separate from AI generation credits. The server service account
needs the appropriate Firestore and bucket object permissions.

The Admin SDK bypasses Firestore Security Rules. Python verification and ownership
checks are essential. For the current server-only architecture, keep direct-client
Firestore/Storage Rules restricted; keep bucket IAM non-public. Do not make rules
public to resolve a permissions error. Review any other clients before changing
deployed rules.

## Hosted verification handoff

Ask the deployment owner to run these with you on the final hosted URL:

| Check | Expected result |
| --- | --- |
| Sign in/out and profile name editing | Works without exposing credentials |
| A creates a project; B signs in | B cannot list/open A's project or media |
| Save sample audio, log out, then reopen as its owner | Audio remains available |
| Save a video preview, then reopen it | Playable combined MP4 |
| Client attempts an admin backend action | Denied before its privileged data operation |
| Admin role is removed, then action is attempted again | Denied |
| Phone browser/QR opens website | Usable account/project sidebar and controls |

Use sample media for this verification; no new Stable Audio generation is needed.
Record the tested URL/date, browser, expected result, and pass/fail for evidence.
Local working behavior was reported by the team; hosted verification must be
recorded separately. The updated admin guard was tested offline here, not against
the team's live Firebase project.

## Optional later task: deleting saved media

There is currently no delete button. Treat deletion as a separate enhancement
after the guard and deployment handoff are verified:

1. Implement an owner-checked backend function that verifies the session, project,
   media record, and reconstructed storage path before any mutation.
2. Define recovery if deletion succeeds in Storage but fails in Firestore, or the
   reverse. Avoid leaving a visible record pointing to a missing file or silently
   losing track of an orphaned upload. A deletion-status record can track retries.
3. Add confirmation naming the exact selected file before the user deletes it.
4. Invalidate that user's loaded file list/player after deletion.
5. Test owner deletion, another user's rejection, repeated deletion, missing
   files, and failures between the two services before using it on real files.

Do not manually delete only a Firestore media document as a cleanup procedure:
that does not delete its Storage object. Bulk project deletion and automated
session/orphan cleanup are not implemented in this checkpoint.

## Known limits for the team

- Admin features are protected only where their backend code actually calls the
  guard. The check page alone does not secure an unrelated dashboard endpoint.
- The Firebase token expires and requires sign-in again; no automatic refresh.
- Accounts are created in the Firebase Console; no public registration/reset UI.
- Unsaved workspace/job state is session-only. Saved files are persistent, but
  reopening a file does not reconstruct an entire editing session.
- Media listing is bounded; complete pagination, quotas, deletion/cleanup, and
  automated backup restoration are not implemented here.
- Audio is limited to 25 MB and stored videos to 100 MB. Current previews use
  the first 1–30 whole seconds of the uploaded clip.

Official references:
- https://firebase.google.com/docs/firestore/using-console
- https://firebase.google.com/docs/firestore/solutions/role-based-access
- https://firebase.google.com/docs/auth/admin/verify-id-tokens
- https://firebase.google.com/docs/storage/admin/start
