# AGENTS.md

SceneSound is a soundtrack studio hosted on **Render**. Its Python web interface uses Streamlit. The main path is **Describe scene → Review & generate → Video preview & export**. Users can also bring their own audio, revise a take, edit a mix, or compare versions. The written brief guides generation. Uploaded footage is used for preview and export. Follow the current [user flow](docs/USER_FLOW.md) when changing navigation or action labels.

## STACK
- **Front end / UI:** Streamlit (`app.py`, `studio_pages/`, `editing_workspace/`, `comparison_player/`, `ui/`)
- **Auth proxy & worker:** FastAPI + Nginx (`auth_gateway.py`, `worker_service.py`, `nginx.conf.template`, `start.sh`)
- **Database, auth & file storage:** Firebase Authentication (Email/Password + verified emails), Cloud Firestore (Native mode), private Firebase Cloud Storage (`firebase_backend.py`, `cloud_storage.py`, `firestore.rules`, `storage.rules`)
- **Local NLP & AI audio:** scikit-learn TF-IDF + rule-based helpers (`mvp/`) and Stability AI Stable Audio API (`mvp/audio.py`, `mvp/generation_jobs.py`)
- **Media & hosting:** FFmpeg/FFprobe (`scene_preview.py`, `mvp/preview_cache.py`), Docker + Render (`render.yaml`, `Dockerfile`, `Dockerfile.worker`)
- **Operations and monitoring.** GitHub Actions probes Streamlit, the auth gateway, and the preview worker twice hourly. A failing service opens an incident issue. Runtime failures and API usage can post to dedicated issues. [Render monitoring and dashboard setup](docs/RELEASE_SETUP.md#render-monitoring)

## COMMANDS
- **Run app locally:** `python -m streamlit run app.py`
- **Run offline regression tests:** `python tools/run_offline_tests.py`
- **Run full pytest suite:** `python -m pytest -q`
- **Run readiness & compatibility checks:** `python tools/check_project.py && python tests/check_merge_dependencies.py`
- **Sync editor tokens after editing `static/tokens.css`:** `python tools/sync_editor_tokens.py`
- **Deploy Firebase deny-all client rules:** `firebase deploy --only firestore:rules,storage`
- **Bootstrap first admin (CLI only):** `python tools/setup_first_admin.py --email admin@example.com`
- **Generation checks.** Use the emulator commands in [release verification](docs/RELEASE_VERIFICATION.md).
- **Media checks:** Install FFmpeg and FFprobe on PATH. Run `python -m pytest -q tests/test_private_upload.py tests/test_comparison*.py tests/test_download_ui.py tests/test_media_flow.py`.
- **Additional component commands:** Prompting, revision, and Web Audio editor checks (see [Verification](README.md#verification)).

## RULES
- Read `docs/PRD.md`, `docs/ARCHITECTURE.md`, and `docs/FIRESTORE_SETUP.md` before changing routes, schemas, or permissions.
- Check sign-in (`require_user`), project ownership (`get_project`), and admin role (`require_admin`) on the server for every protected page and action.
- Add or update a test for every feature or bug fix; keep changes small and propose a plan first.
- Keep `browser_session.py` and `app.py` working in both `HttpOnly` cookie mode (`SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1`) and `sessionStorage` mode, and keep `editing_workspace/frontend/tokens.css` synced with `static/tokens.css`.
- **Generation recovery.** Restore the saved attempt on refresh. Poll its provider ID, reuse completed media, and preserve the quota reservation when acceptance is uncertain. [Worker and spending decisions](docs/DECISIONS.md)
- **Uploads and comparison:** Validate new uploads through `media_upload.py`. Keep signed URLs out of logs and project records. Only a server ticket selects a staging object. Never reuse preview bytes after changing the source, duration or mix.
- **Component-specific rules:** Keep prompting and revision parsing local/deterministic (`mvp/`) with zero paid API calls before generation, and keep Web Audio timeline edits non-destructive.

## NEVER
- Never read, print, log, or commit secret keys, `.env`, `.streamlit/secrets.toml`, or service-account JSON.
- Never trust browser state, widget keys, or client-supplied `role` / `owner_id`.
- Never add new libraries without asking first, and never delete, skip, or weaken tests to make them pass.
- Never trigger Stable Audio API calls automatically on page load or auto-retry failed `POST` submissions.
- Never expose `bootstrap_first_admin` in the UI or allow direct client access through `firestore.rules` or `storage.rules`.

## Product UX and visual style

- Give each stage one clear next action. **Create prompt** prepares editable text. **Generate audio** spends provider credits. Keep playback and download beside the result they act on. Place optional editing and comparison tools where users can reach them without interrupting the three-step flow.
- Use the light Pearl Blue palette. Group related controls on softly tinted panels. Use dark ink for primary buttons, outlined secondary controls, and blue for selection, focus, and progress. Reserve the metallic gradient for branding. Use solid surfaces behind instructions and button labels.
- Use Michroma for the wordmark and short display headings, Manrope for body copy and controls, and IBM Plex Mono for technical labels and timestamps. Give separate stages more space than fields within one group. On phones, stack controls in task order and keep media within the available width.
- Reuse native Streamlit controls and shared styles. Take design values from [the canonical tokens](static/tokens.css). After editing them, run `python tools/sync_editor_tokens.py` so the separately served editor gets the same values. The [design system](docs/design-system.md) explains component states, typography, and motion. Its MVP screenshots are historical references for appearance.
- Keep labels visible, keyboard focus easy to follow, and touch targets at least 44 × 44 px where possible. Pair status colors with text that explains the next action. For example, a pending job should offer **Check generation status**. Respect reduced motion and keep the wordmark readable when animation is unavailable.

## API calls, usage, and recovery

The web backend owns the Stable Audio key (`STABILITY_API_KEY`). Keep it in server configuration. Keep provider credentials, raw error bodies, and private prompts out of client diagnostics and GitHub notifications. The [provider adapter](mvp/audio.py) implements two distinct operations:

| User action | Server operation | What to preserve |
| --- | --- | --- |
| **Generate audio** or **Generate next version** | Verify the project owner and reserve the attempt and daily allowance in Firestore. Then send the reviewed prompt and duration to `POST /v2beta/audio/stable-audio/text-to-audio` and store the ID returned with HTTP 202. | A double click or two open windows must still produce one submission and one allowance charge. If submission times out before the ID is confirmed, preserve the uncertain attempt and explain the risk of starting another. |
| **Check generation status** | Send `GET /v2beta/audio/results/{generation_id}` for the saved ID. HTTP 202 means processing. HTTP 200 with valid audio lets the app save the MP3 privately and attach its media ID to the attempt. | A lookup timeout can retry the same ID. Concurrent checkers share the saved job. Refreshing or reopening a completed result uses the saved media. |

The Render Blueprint sets the allowance to **four generations per user per UTC day**. Read the effective server setting when displaying the limit. Count submissions and status checks separately in the admin dashboard. Record estimated credits once on first audio receipt, even if a storage retry fetches it again. Stable Audio responses supply no token count. An optional GitHub usage comment reports the call outcome and estimate. Retrying its delivery must only resend the notification. [Dashboard setup and reporting](docs/RELEASE_SETUP.md#api-usage-dashboard)

## Product behaviors to preserve

- **Home and private projects.** Keep the prerecorded example accessible before sign-in so a visitor can hear the product without spending credits. Verified users open or create a project before entering the studio. Use `require_user(session)` for identity and `get_project(session, project_id)` for ownership. Call `require_admin(session)` inside each privileged backend function. Keep one project's private media and editing state isolated when switching projects.
- **Scene brief and prompt review.** Let the creator describe the scene, select a preset or custom mood, choose the sound type, and request 5–20 seconds. **Find sound ideas** uses local TF-IDF similarity to suggest optional text references. Preserve the creator’s selections, emphasis, and exclusions. **Create prompt** opens Step 2 with editable instructions. The creator can change those instructions or use an existing recording before spending credits.
- **Revision and version history.** Keep the last completed take playable while another is pending. **Revise your soundtrack** lets the creator say what to keep or change and review a new draft. Only **Generate next version** starts that take. Preserve its parent ID and feedback so opening Version history can bring back the earlier take and its prompt.
- **Project library and saving.** Keep Project library and Version history together in the studio sidebar. The library opens private audio or footage. History reopens a generated version on Review & generate. Show **Changes saved** after a successful save. If a save fails, keep the available file downloadable and offer a retry on that same file. A conflicting project edit needs an explicit reload before overwriting another session’s work.
- **Editing a mix.** Preserve trimming, layering, fades, gain, mute/solo, and organization by mood. **Keep alternative take** keeps an editable option for this visit. **Create version** renders the audible mix to a WAV and saves it to the project. Make that distinction visible before a reload or project switch because the unfinished multitrack timeline is temporary.
- **Comparing takes.** Let the creator choose two to four distinct soundtracks and switch between them at the same point in the footage, so the sound is the variable being compared. Keep a take listed once when autosave gives it a media ID. Preserve the chosen favorite and version names. Comparison previews use their own mix settings.
- **Playback and export.** Show elapsed playback time and keep play/pause, seek, mute, and download beside the selected take. **Combine audio + video** starts the soundtrack at time zero and replaces the original sound by default. Users can retain original audio, adjust levels, and apply an end fade. Trim long audio and leave silence after short audio. Apply these settings to the MP4. An audio-only download keeps the selected source recording or rendered editor mix. Reuse a cached preview only when its footage, soundtrack, settings, and renderer version match.

For changes to hosting or session handling, use the [Render Blueprint](render.yaml), [container startup script](start.sh), and [cookie guide](docs/HTTPONLY_COOKIE_AUTH.md). Render routes the UI and authentication gateway through Nginx. The direct local Streamlit command starts just the UI.
