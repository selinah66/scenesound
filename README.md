# SceneSound

**Create a soundtrack from a scene description, explore alternatives, and preview the result with your footage.**

TAC 459 · Applied Natural Language Processing and Generative AI · Team capstone

[Open SceneSound (Render)](https://scenesound-jy4e.onrender.com/) · [GitHub repository](https://github.com/selinah66/scenesound) *(Member 6: confirm final public URL before submission)*

## About the project

SceneSound helps filmmakers explore ambience, sound effects and instrumental music for short scenes. It combines local Python NLP, Stable Audio generation, an audio editor and version comparison in a Streamlit website.

Users describe the sound they want, review an editable prompt, generate audio and combine it with uploaded or example footage. They can revise a soundtrack through written feedback, organize takes by mood and compare different versions against the same scene.

The written description drives generation. Video uploads provide footage for previewing; the app does not automatically analyze their visual content. Editors remain responsible for selecting, synchronizing and mixing final production audio. SceneSound is a student-built application using Stability AI technology.

## Pages and user flow

| Page | Main actions |
| --- | --- |
| **Home** | Sign in or create an account, then open or create a project directly on the page. Explore the features and prerecorded example. |
| **1 · Describe scene** | Enter a scene, mood, audio type and duration. Optionally retrieve sound ideas, then create/update a prompt to open Step 2. |
| **2 · Review & generate** | Import existing audio at the top, or review a prompt and generate audio. After playback, optionally choose a sound direction or write a custom description to revise the prompt. |
| **3 · Video preview & export** | Upload an MP4 or select example footage, choose audio, adjust mix settings and download a combined video. |
| **Editor (optional)** | Trim, fade, layer and organize takes. Create a completed version, preview the mix and download audio or video. |
| **Compare (optional)** | Compare up to four versions with the same footage, select a preferred version and download audio or video. The preference saves automatically. |

### Accounts and projects

Home contains the **Sign in / Create account** form. After sign-in, **Open or create a project** appears directly on Home. Opening or creating a project continues to Step 1. New accounts receive the client role. Protected operations verify the current identity and project ownership on the server; admin reporting requires a separate application-admin role.

Scene settings, reviewed prompts, revision metadata and mood organization persist with the project. A **Changes saved** indicator appears after successful metadata autosave. Imported soundtracks, selected source footage and completed editor versions now save automatically to the private project library. A failed save shows a warning and a retry action; available local files remain downloadable.

**Project library** and **Version history** stay together in the sidebar on every studio page. The library opens stored audio/video; history opens earlier generated versions and their prompts. Opening a history item takes you to Review & generate. Save failures still expose **Retry saving**; conflicting saved revisions require an explicit, confirmed reload. Backup/import utilities remain in the codebase, but the optional Advanced backup panel is no longer shown.

### Sign-in after reloading

The existing short-lived login is remembered in this tab using browser session storage. Reloading the page restores it, and Firebase/server-session verification still runs before private data is read. The selected project ID is restored as a candidate and ownership is rechecked. Passwords, refresh tokens, service-account credentials and Stability API keys are not stored by the browser bridge.

Signing out revokes the server session and clears the browser copy. Closing the tab, Firebase session expiry or unavailable browser storage can require sign-in again. Browser restoration is not multi-day authentication, and it does not restore an unfinished editor arrangement. The Home page provides a manual sign-in fallback if the restore component cannot load.

### Prompting and iteration

Choose a preset or custom mood, an audio category and a generation duration from **5 to 20 seconds**. Optional controls support intensity, emphasis and exclusions. **Find sound ideas** retrieves text descriptions for the user to review and select.

**Create prompt** and **Update prompt** open Step 2 automatically. The prompt editor lives on Step 2, immediately above the explicit generation controls. After hearing a version, the visible **Revise your soundtrack** panel offers an optional sound-direction dropdown and a **My own sound description** choice. Add any details to keep/change, then choose **Update prompt with these changes**. The app drafts a revised prompt, retains its parent-version relationship and opens it for editing on Step 2. Review the revised instructions above, then choose **Generate next version** when ready. Updating the prompt itself does not submit an audio-generation request.

### Editing, mixing and comparison

The editor supports clip trimming, fades, layered tracks, volume, mute/solo, takes and mood bins. **Create version** renders a completed mix and saves it privately. No second save action is needed when storage succeeds. An unfinished timeline is temporary until a completed version is created. **Keep alternative take** retains another edit during this visit; it does not render a privately saved audio file. Naming dialogs use **Create version**, **Keep alternative take** or **Apply name** according to the action. The Download audio / video menu supports WAV, MP3 and combined MP4 output, with a prepared-file playback preview. The editor also retains A/B playback of two completed mix snapshots without changing the current timeline.

On Preview & export, the soundtrack replaces the original video audio by default. Mix settings can retain original sound, adjust levels and apply an ending fade. These settings affect the rendered video; an original audio-only download retains the source recording.

Comparison lists open and saved project soundtracks in one **Soundtracks to compare** picker. There is no separate Load/Add step. Optional uploads support soundtracks made elsewhere. **Combine soundtracks with video** creates a video preview for each chosen version. The preferred soundtrack, its name changes and its selected video preview save automatically. Comparison supports up to four versions. Its player switches soundtracks at the same scene position. Comparison previews use their own settings and do not inherit the main preview page's mix adjustments.

## Local setup

The repository's CI configuration targets Python **3.11 and 3.12**. FFmpeg and FFprobe must be available on the machine running the app.

From the repository root, where `app.py` is located:

```bash
python3 -m venv .venv
```

Activate the environment on macOS/Linux:

```bash
source .venv/bin/activate
```

Or in Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

On macOS with Homebrew, install the media tools:

```bash
brew install ffmpeg
```

Verify both tools:

```bash
ffmpeg -version
ffprobe -version
```

Configure the services below, then check and launch:

```bash
python tools/check_project.py
python -m streamlit run app.py
```

Open the local address printed by Streamlit. Launching locally does not deploy a public website.

## Service configuration

Private studio features use Firebase Email/Password Authentication, Firestore and a private Cloud Storage bucket. Stable Audio generation uses the team's Stability API account.

For local development, configure `.streamlit/secrets.toml`. On Streamlit Community Cloud, configure the same settings in the app's private Secrets settings.

| Setting | Location | Purpose |
| --- | --- | --- |
| `STABILITY_API_KEY` | Top level | Authenticates provider generation and status requests. |
| `SCENESOUND_DAILY_GENERATION_LIMIT` | Top level or environment variable | Controls new generations per user per UTC day. The default is four; zero blocks new submissions while retaining retrieval of existing jobs. |
| `web_api_key` | Under `[firebase]` | Identifies the Firebase project for account registration and sign-in. |
| `storage_bucket` | Under `[firebase]` | Names the private media bucket, without a `gs://` prefix. |
| `service_account_json` | Under `[firebase]` | Supplies server-side Firebase credentials as a JSON string. |

Keep top-level settings above `[firebase]` in TOML. The generation-limit environment variable takes precedence over its Secrets value. Use credentials and a bucket belonging to the intended Firebase project. Real credentials stay outside source control, screenshots and submission archives.

Home's prerecorded example can be viewed without signing in or submitting a model request. Existing audio can be played, edited and combined with footage without a fresh generation. The current runtime does not require a Gemini key.

For deployment, retain the repository-root `app.py` entry point, `requirements.txt`, `packages.txt` and `.streamlit/config.toml`. `packages.txt` specifies FFmpeg for the hosted system-package installation. Further setup details are in [release setup](docs/RELEASE_SETUP.md).

## AI tools and architecture

| Component | Technology and responsibility |
| --- | --- |
| Reference retrieval | scikit-learn TF-IDF vectors and cosine similarity rank 12 illustrative text descriptions. Users choose which references to include. |
| Prompt construction | Local Python templates combine the scene, mood, audio category, duration, constraints and selected references. |
| Mood and revision support | Local heuristics and rule-based NLP suggest moods, interpret revision requests and retain preferences. |
| Audio generation | The Stable Audio adapter requests `stable-audio-3` with MP3 output. The app uses pretrained API inference. |
| Interface | Streamlit provides the public Home page, authenticated studio pages and shared project controls. |
| Audio editor | An embedded HTML/CSS/JavaScript component uses Web Audio for playback and editing. |
| Accounts and persistence | Firebase Authentication, Firestore and Cloud Storage support accounts, roles, owned projects, job records and private media. |
| Media processing | FFmpeg/FFprobe inspect footage, prepare bounded playback audio and render combined video previews. |

TF-IDF is lexical retrieval rather than a neural semantic model. Mood/revision helpers use local rules rather than a separate generative language model. No audio-model training or fine-tuning is performed in this application.

The generation path validates the reviewed request, verifies project ownership, reserves an app allowance and records an attempt before contacting Stable Audio. Status checks reference the existing provider ID. Completed recordings and metadata are saved privately. Preview generation combines existing media and can reuse a matching private preview cache.

## Repository structure

| Path | Contents |
| --- | --- |
| `app.py` | Final Streamlit entry point and navigation. |
| `studio_pages/` | Home, scene, generation, preview, editor, comparison and revision renderers. |
| `studio_state.py` | Project-scoped scene inputs separated from temporary widget state. |
| `mvp/` | Active local NLP, prompting, iteration, generation, quota and preview-cache modules. Its directory name is retained from the shared MVP. |
| `firebase_backend.py`, `firebase_ui.py`, `auth_gateway.py` | Accounts, email verification, password reset, login rate limiting, `HttpOnly` cookie sessions, inline Home project controls and studio sidebar. |
| `browser_session.py`, `browser_session_frontend/`, `rate_limits.py` | Session/reload restoration (`HttpOnly` cookie + `?project=` query sync or `sessionStorage` bridge) and per-user upload / per-visitor page rate limits. |
| `cloud_storage.py`, `media_ui.py`, `audio_metadata.py` | Private file persistence, metadata and saved-file opening controls. |
| `project_state.py`, `project_tools_ui.py`, `project_backup.py` | Saved drafts/history and autosave recovery; backup/import helpers are retained outside the active UI. |
| `generation_ui.py` | Generation, status, recovery and allowance controls. |
| `audio_catalog.py`, `audio_playback.py`, `audio_player_frontend/`, `media_audio.py` | Available audio records, high-contrast elapsed-time playback and bounded PCM conversion. |
| `media_autosave.py` | Completed media autosave, deduplication and explicit retry after a failed save. |
| `scene_preview.py`, `video_preview_ui.py`, `worker_service.py` | Video inspection, mixing, combined MP4 output and dedicated FastAPI FFmpeg preview worker. |
| `editing_workspace/` | Python editor bridge and complete frontend assets. |
| `comparison_ui.py`, `comparison_state.py` | Comparison records, selection, naming, playback and exports. |
| `comparison_player/` | Shared switching-player Python module and its JavaScript asset. |
| `ui/`, `static/` | Branding, styling, feature assets and public demonstration media. |
| `data/` | The sound-description CSV used by local retrieval. |
| `examples/` | Curated prompt, generated-audio, sample-music, footage and comparison examples. |
| [AGENTS.md](AGENTS.md) | Project guidance for AI coding tools, including setup, product behavior, UI style, and API usage. |
| `render.yaml`, `Dockerfile`, `Dockerfile.worker`, `nginx.conf.template`, `start.sh` | Render web + worker container deployment and Nginx reverse proxy configuration. |
| `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md` | One-page product plan, system/data diagram and dated architectural decisions. |
| `docs/CONTRIBUTING.md` | Team contribution and pull-request guidance. |
| `screenshots/`, `docs/` | Historical UI evidence, setup, technical guides and design documentation. |
| `test_*.py`, `tests/` | Offline unit checks, UI checks and integration tests. |
| `tools/` | Readiness, liveness and editor-token synchronization utilities. |
| `archive/` | Historical entry-point code. |

Keep the complete page and editor packages, including their `__init__.py` files and frontend assets. The comparison component is imported as `comparison_player.player`. Copying an update should merge matching files into existing folders rather than replace a complete folder with only changed files.

`static/tokens.css` is the canonical token stylesheet. The embedded editor serves its own synchronized copy. After changing the tokens, run:

```bash
python tools/sync_editor_tokens.py
```

## Generation and recovery

New audio generation can consume provider credits. Playing, downloading, revising prompt text, comparing existing tracks and assembling a video do not submit a new audio generation.

The app allows one active generation per project and uses a per-user daily allowance across projects. Job IDs and attempt state are stored in Firestore so a user can sign back in and reopen the same project to check the same request. An uncertain submission is not automatically repeated. A short status-check lease prevents two sessions from retrieving and saving the same job concurrently.

**Forget pending request** stops app tracking. It does not cancel the provider's work or guarantee a refund. A new generation is a separate explicit request. The app's allowance records are operational counters, not a provider billing statement.

## Screenshots

These images show the earlier shared MVP. The current final product uses the three-step navigation and optional editor/comparison pages described above.

**Figure 1. Submitted generation with status and recovery controls.**

![Historical MVP generation status and recovery](screenshots/01-generation-status.webp)

**Figure 2. Completed generated audio with playback and download.**

![Historical MVP completed audio player](screenshots/02-completed-audio.webp)

**Figure 3. Video footage combined with an audio track for preview and export.**

![Historical MVP combined video preview](screenshots/03-video-preview.webp)

## Included examples

The supplied files cover several workflows. The saved prompt/generated result, historical sample-song preview and A/B comparison examples are distinct demonstrations.

| File | Contents and use |
| --- | --- |
| [scenesound_prompt.txt](examples/scenesound_prompt.txt) | A reviewed prompt for a tense rainy city alley at night, with distant traffic, a selected text reference and a 10-second target. |
| [scenesound_generated.mp3](examples/scenesound_generated.mp3) | The team-supplied generated recording associated with that historical prompt; approximately 10 seconds. |
| [scenesound_test.mp3](examples/scenesound_test.mp3) | The existing sample song **Echoes by Scott Buckley**, approximately 6 minutes 4 seconds. |
| [scenesound_test_preview.mp4](examples/scenesound_test_preview.mp4) | Approximately 68 seconds of nighttime footage combined with the sample song. |
| [preview-demo.mp4](examples/preview-demo.mp4) | A small 10-second synthetic moving-pattern clip with audio, also used by media tests. |
| [demo_video.mp4](examples/demo_video.mp4) | Approximately 10 seconds of silent example footage for combining with a selected soundtrack. |
| [demo_audio_A.m4a](examples/demo_audio_A.m4a) | A 10-second comparison recording and audio-decoding test asset. |
| [demo_audio_B.m4a](examples/demo_audio_B.m4a) | A second 10-second comparison recording and audio-decoding test asset. |

The public Home page plays [home-demo.mp4](static/home-demo.mp4), which already contains both footage and sound. The historical 68-second sample-song preview does not contain the separate 10-second generated recording.

## Verification

Readiness checks inspect required files, Python syntax, page/editor exports, matching editor tokens and media-tool availability:

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
```

Run the documented offline regression suite from the repository root:

```bash
python tools/run_offline_tests.py
node tools/check_browser_session.js
node tools/check_audio_player.js
```

See [User flow](docs/USER_FLOW.md) for the Step 2 import section, visible optional refinement panel, control placement and remaining browser acceptance checks.

For the broader suite, install development dependencies:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Some tests need Streamlit/Firebase SDKs or local Firebase emulators. A skipped emulator test is not a live-service pass. Offline tests use simulated service/UI boundaries; the audio-reliability checks also exercise real local media conversion where tools are available.

The GitHub Actions workflow at `.github/workflows/gemini.yml` runs SceneSound checks despite its inherited filename. The Render health workflow checks the web app, auth gateway and preview worker every 30 minutes. See [monitoring setup](docs/RELEASE_SETUP.md#render-monitoring). Neither a liveness response nor offline unit tests verifies the full hosted user journey. See [release verification](docs/RELEASE_VERIFICATION.md) for testing scope.

## Known limitations

- Footage is not automatically analyzed or synchronized to sound cues, dialogue or beats.
- The small text reference collection and rule-based revision helpers can miss synonyms, exclusions and intended meaning. Users review prompts and outputs.
- Main generation requests are limited to 5–20 seconds. Prepared playback, the editor and main video previews use up to 30 seconds.
- A soundtrack shorter than the selected preview can leave silence at the end. Automatic looping is not implemented.
- Unfinished multitrack arrangements remain browser/session state. Create a completed version to save its rendered audio, or export/download before logout, project switching or reloading. Successful autosave does not restore the unfinished multitrack arrangement.
- Project library and version history lists are bounded. Optional ZIP backup utilities remain backend-only; the active UI has no backup export/import panel.
- Reloads retain a valid login in the same tab; authentication can still expire, and service/network failures can interrupt saves or retrieval. Reauthenticate and reopen the owned project as needed.
- Existing screenshots document the earlier MVP. Current hosted account, permission, playback and mobile behavior require real-browser testing.

## Media attribution

The following credit applies to `examples/scenesound_test.mp3` and its use in `examples/scenesound_test_preview.mp4`:

**Echoes by Scott Buckley** | www.scottbuckley.com.au  
Music promoted by https://www.chosic.com/free-music/all/  
Creative Commons CC BY 4.0  
https://creativecommons.org/licenses/by/4.0/

The repository does not contain complete provenance for all supplied footage and other demonstration assets. The known song credit does not establish the source or license of unrelated media.

## Technical references

- [scikit-learn: TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn: cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [Streamlit documentation](https://docs.streamlit.io/)
- [Firebase documentation](https://firebase.google.com/docs)
- [Stable Audio API documentation](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [FFmpeg documentation](https://ffmpeg.org/documentation.html)

## Private media uploads

Generate and Compare accept MP3, WAV, M4A, FLAC and OGG files up to 25 MiB and 30 seconds. Preview accepts MP4 video from 1 to 30 seconds, up to 4096 × 2160 pixels by area. The Render blueprint sets `SCENESOUND_MAX_VIDEO_MB=25` (MiB). The app defaults to 100 MiB when unset. A 50 ms duration allowance accommodates container rounding. Audio-only downloads keep the chosen source format. Video comparison renders the same segment with each selected track, replacing the original audio. Use Preview for original-audio mixing, volume and fade controls.

### Storage setup for Member 4

1. Keep Firebase client rules deny-all and bucket IAM private. Use the existing server service account with signing credentials and object create, read and delete access. The uploader uses the existing verified project session. No new browser credentials or Firestore collections are needed.
2. In a test bucket, merge a CORS entry for the exact HTTPS studio origin with method `PUT`, response headers `Content-Type` and `x-goog-if-generation-match`, and maxAgeSeconds 300. Add an object lifecycle delete rule scoped to prefix `staging/` and age 1 day for abandoned uploads. Preserve other rules.
3. Set `SCENESOUND_DIRECT_UPLOADS=1` on the web service and restart. Choose one file at a time. The browser sends bytes to the signed object. The server checks the object and decodes it before project autosave. A grant and a durable save each count against upload throttling. If the transfer expires, select the file again. Unset the flag to return to validated Streamlit uploads.

### Release checks for Member 6

Run the media checks in AGENTS.md with FFmpeg and FFprobe installed. The automated tests use mocked storage. Record the deployed revision and test account roles separately.

- On staging, upload examples/demo_audio_A.m4a and demo_audio_B.m4a, then examples/demo_video.mp4. Verify the PUT goes to storage and the private project library reopens all three files after login. Confirm a second account cannot open them. Check the media records for the correct owner, project, size and hash. Do not record signed URLs.
- Pause a test transfer before PUT for over five minutes. Expect storage to reject it and no project record to appear. Retry with a new grant. Confirm corrupt, empty, overlong, oversized and unsupported files do not enter the library.
- In Compare, select two, then three and four distinct versions. Combine soundtracks with video. Switch during playback and check the scene position, favorite and saved names. Download the selected audio and MP4 under distinct names and play both outside the app. Check that changing duration invalidates the old video. Repeat Preview with silent footage and with original sound, volume and fade enabled.
