# Soundtrack generation handoff

## What I built

- **Recoverable generation.** I connected Stable Audio requests to the signed-in user’s project in Firestore. A double-click submits one request. If the user refreshes, they can reopen the project, check the same request, and play or download the MP3 when it’s ready. [Generation code](mvp/generation_jobs.py)
- **Usage limits.** I added a daily allowance shared across each user’s projects. A confirmed rejection releases the slot. A request that may have reached Stable Audio still counts. Checking status, playing audio, downloading, and building previews use no additional slots. [Usage code](mvp/generation_usage.py)
- **Admin dashboard.** I added **Show generation dashboard** to the admin sidebar so the team can see daily usage, how long jobs have been waiting, and recent failures. Each report checks the signed-in user’s admin role. [Dashboard code](admin_generation_ui.py)
- **Preview caching.** I connected the existing FFmpeg renderer to private project storage. Reopening a preview reuses the saved MP4. Changing the footage, soundtrack, volume, or fade builds a new preview. [Preview code](mvp/preview_cache.py)

## What to do next

- **Connect revisions to the previous take.** The current form creates standalone takes. To connect revisions, pass the reviewed prompt, duration, user feedback, and previous version ID to the [generation control](generation_ui.py). Only the **Generate audio** button should submit a request. If submission times out, show its saved status before offering another attempt.
- **Look up generation records.** Use `attempt_id` to look up the generation record, `provider_id` to check progress with Stable Audio, and `media_id` to open the saved MP3.
- **Preview the selected mix.** Pass the selected version’s final mixed audio to the [preview control](video_preview_ui.py) so the exported MP4 includes the user’s edits.
- **Set the demo allowance.** Set `SCENESOUND_DAILY_GENERATION_LIMIT` for the demo. The current default is four generations per user per UTC calendar day.

## What still needs a live check

All 39 automated tests passed locally with Firebase emulators, simulated Stable Audio responses, and real FFmpeg rendering. On the deployed app, use a dedicated test project to verify these two flows:

1. Generate one soundtrack with Stable Audio, refresh, and reopen the project. Check that the same attempt completes, the MP3 plays and downloads, and usage increases only once.
2. Open the dashboard as a test admin. Verify that a regular client cannot open it or access another user’s saved media. Remove the test admin role and confirm that dashboard access ends when the report is refreshed.

[Function signatures, Firestore paths, and test commands](docs/member-5-handoff.md) · [Firebase setup and role checks](BACKEND_HANDOFF.md)
