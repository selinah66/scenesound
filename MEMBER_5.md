# Annie’s contribution · Generation, usage and admin

I built the part of SceneSound that keeps track of a generation from the moment a user clicks **Generate audio** until they can reopen the finished soundtrack. The MVP already had a Stable Audio client and an FFmpeg renderer. I connected those to Selina’s account, project and private-media backend so a user can leave a project, come back, and pick up the same request.

## What changed for users and admins

| When someone… | What this branch does | Code to review |
| --- | --- | --- |
| Clicks **Generate audio** twice or refreshes mid-generation | Reserves one attempt in Firestore before calling Stable Audio. Reopening the project restores the pending job. **Check generation status** uses its saved provider ID. | [Job lifecycle](mvp/generation_jobs.py) and [studio controls](generation_ui.py) |
| Generates from two projects on the same account | Checks the user’s daily allowance and reserves a slot in the same transaction as the job. Two tabs competing for the last slot can start only one generation. | [Quota policy and usage records](mvp/generation_usage.py) |
| Needs to investigate a long wait or a failed attempt | An app admin can open **Show generation dashboard** in the sidebar to see waiting times, daily usage and recent outcomes. The backend checks the current admin role each time it reads the report. | [Dashboard](admin_generation_ui.py) and [report query](mvp/generation_usage.py) |
| Previews the same footage and edited audio again | Reuses the private MP4 for that project. Changing the footage, mix, volume or fade produces a different cache key. | [Preview cache](mvp/preview_cache.py) and [preview controls](video_preview_ui.py) |

## What teammates need when integrating

- **Cici and Jamie — prompt revisions.** Pass the final edited prompt, duration, feedback and parent version ID into the generation control. The current studio form creates standalone takes. Only an explicit **Generate** action should call `submit`. If a submission times out before the provider returns an ID, show the uncertain state. Automatically resending could spend credits twice.
- **Selina and Lana — saved versions and edits.** Keep the app’s `attempt_id`, Stable Audio’s `provider_id`, and the saved file’s `media_id` distinct. Use the attempt to trace the request, the provider ID to check progress, and the media ID to open the private result. Pass the final mixed audio bytes to the preview control so the filmmaker hears the selected edit.
- **Beamlak — release settings and tests.** The provisional allowance is **one generation per user per UTC day**, shared across that user’s projects. Set `SCENESOUND_DAILY_GENERATION_LIMIT` for the demo. A confirmed submission rejection frees the slot. An uncertain submission continues to count. Checking status, playing, downloading and building a video preview do not spend another slot.

## How to review my part

In a dedicated SceneSound test project, build a prompt, generate once, refresh the page, and reopen the same project. Choose **Check generation status**, then play and download the MP3. The attempt and provider IDs should stay the same, and usage should increase only once. Use a designated SceneSound app-admin account to inspect the attempt from the dashboard.

Before branch publication, **39 automated tests passed locally** using Firebase emulators, simulated Stable Audio responses and real FFmpeg rendering. Hosted client/admin access, role revocation, private playback and a real provider generation still need a recorded check on the team deployment. The [technical handoff](docs/member-5-handoff.md) includes exact function signatures, Firestore paths and test commands. The [Firebase backend handoff](BACKEND_HANDOFF.md) covers account roles and private storage setup.
