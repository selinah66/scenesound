# SceneSound

**Create a soundtrack from a scene description, explore alternatives, and preview the result with your footage.**

USC TAC 459 (Fall 2026) · Group 4 · Applied Natural Language Processing and Generative AI · Team Capstone

- **Public Website (Desktop & Mobile):** [https://scenesound-jy4e.onrender.com/](https://scenesound-jy4e.onrender.com/)
- **GitHub Repository:** [https://github.com/selinah66/scenesound](https://github.com/selinah66/scenesound)
- **Team Members:** Selina Hui · Annie Gu · Lana Do · Cici He · Beamlak Tesfaye · Jamie Chiang

## Product summary

SceneSound helps filmmakers create the right sound for any scene. Describe the mood and AI drafts an editable prompt. Refine it with plain-English feedback, then generate a custom soundtrack with Stable Audio. Upload your clip to preview the audio against your footage, then edit, compare versions, and export.

## Live website, mobile QR code & submission deliverables

| Deliverable | Status / Link |
| --- | --- |
| **Desktop & Mobile Website** | [https://scenesound-jy4e.onrender.com/](https://scenesound-jy4e.onrender.com/) |
| **Final Product Screenshots (5 Desktop + 5 Mobile)** | [screenshots/final/](screenshots/final/README.md) · Committed (5 desktop + 5 mobile PNGs) |
| **Final Product Roadmap (2-page)** | [docs/ROADMAP.md](docs/ROADMAP.md) · [SceneSoundRoadmapRev (Google Doc)](https://drive.google.com/file/d/13cguAyXC_X4ep5o1FTZ2tUb06OR-X5A9/view?usp=drivesdk) |
| **Final Video Recording (8–12 min)** | [Video Link](https://drive.google.com/file/d/10qw398WyjG3Q86AUgOVyoRMhGskdwctW/view?usp=sharing) |
| **Final Presentation (PDF + Slides)** | [Final Presentation Slides PDF](https://drive.google.com/file/d/1NSmUvP8Y0OXsUI5Br2wt-FVFdrbPvxd7/view?usp=sharing) |
| **Product Showcase Slides** | [Group 4 Showcase Slide Link](https://docs.google.com/presentation/d/16g9DM8ftpQUNQ6cdatwHApU-2QLc1MaHWpWmUNAMats/edit?usp=sharing) |
| **Original Shared MVP** | [Commit `bce9e18`](https://github.com/selinah66/scenesound/tree/bce9e18) · [Historical MVP screenshots](screenshots/) |
| **Three Small-Group Prototypes** | [Prototype 1 (Annie + Lana)](https://github.com/selinah66/scenesound/tree/prototype-1-annie-and-lana) · [Prototype 2 (Cici + Beamlak)](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak) · [Prototype 3 (Selina + Jamie)](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie) · [Full Prototype Index](docs/PROTOTYPE_INDEX.md) |

**Mobile QR Code:**

![SceneSound mobile website QR code](docs/scenesound-qr.png)

## About the project

SceneSound helps filmmakers create the right sound for any scene in one workspace: describe the mood and scene so local AI drafts an editable prompt, refine it with plain-English feedback, generate a custom soundtrack with Stable Audio, upload your clip to preview the audio against your footage, and then edit, compare versions, and export. Local Python handles retrieval, prompts, revisions, mood bins, and track editing before or alongside Stable Audio API synthesis and FFmpeg video export.

The written description drives generation. Video uploads provide footage for previewing and A/B auditioning; the app does not automatically analyze visual frames or song cuts. Editors remain responsible for selecting, synchronizing, and mixing final production audio. SceneSound is a student-built application using Stability AI technology.

## Pages and user flow

| Page | Main actions |
| --- | --- |
| **Home** | Sign in or create an account, then open or create a project directly on the page. Explore the features and prerecorded example. |
| **1 · Describe scene** | Enter a scene, mood, audio type and duration. Optionally retrieve sound ideas, then create/update a prompt to open Step 2. |
| **2 · Review & generate** | Import existing audio at the top, or review a prompt and generate audio. After playback, optionally choose a sound direction or write a custom description to revise the prompt. |
| **3 · Video preview & export** | Upload an MP4 or select example footage, choose audio, adjust mix settings and download a combined video. |
| **Editor (optional)** | Trim, fade, layer and organize takes. Create a completed version, preview the mix and download audio or video. |
| **Compare (optional)** | Compare up to four versions with the same footage, select a preferred version and download audio or video. The preference saves automatically. |

### Accounts, projects, and reload persistence

Home contains the **Sign in / Create account** form. After email verification and sign-in, **Open or create a project** appears directly on Home. New accounts receive the `client` role. Protected operations verify identity and project ownership on the server, while admin reporting requires a separate `admin` role.

Scene settings, reviewed prompts, revision metadata, and mood organization persist with the project. A **Changes saved** indicator appears after metadata autosave. Imported soundtracks, selected source footage, and completed editor versions save automatically to the private project library; save failures expose **Retry saving**, while conflicting edits require an explicit reload. **Project library** and **Version history** stay together in the studio sidebar on every page.

In production on Render (`SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1`), authentication uses a signed, revocable `HttpOnly; Secure` session cookie issued by `auth_gateway.py` with `?project=` tab selection restoration (`browser_session.py`); in direct local `streamlit run` mode without the gateway, browser `sessionStorage` bridges same-tab reloads. Reloading re-verifies the session and project ownership on the server before reading private data. Passwords, refresh tokens, service-account credentials, and Stability API keys are never stored in browser storage.

### Prompting and iteration

Choose a preset or custom mood, an audio category (`Ambience`, `Sound effect`, `Instrumental music`), and a duration from **5 to 20 seconds**. Optional controls support intensity, emphasis, and exclusions. **Find sound ideas** retrieves text references locally for the creator to review and select.

**Create prompt** and **Update prompt** open Step 2 automatically with an editable prompt immediately above generation controls. After hearing a take, **Revise your soundtrack** offers a sound-direction dropdown and plain-English feedback box. **Update prompt with these changes** drafts a revised prompt while retaining exclusions and parent-version lineage without spending credits until **Generate next version** is clicked.

### Editing, mixing, and comparison

The Web Audio editor supports clip trimming, fades, layered tracks, volume, mute/solo, takes, and mood bins. **Create version** renders a completed WAV mix and saves it privately; unrendered timeline edits stay in session state during the visit, and **Keep alternative take** holds another local option without saving a file. The download menu exports WAV, MP3, or combined MP4.

On **3 · Video preview & export**, the soundtrack replaces original video sound by default, with mix controls to keep original audio, balance levels, and apply an end fade. **Compare (optional)** builds synchronized video previews for 2–4 chosen takes against the same footage so creators can switch seamlessly at the same timestamp, save a favorite, and export MP3 or MP4.

## Final product screenshots (5 Desktop + 5 Mobile)

All 10 captures below were taken on the live Render deployment (`https://scenesound-jy4e.onrender.com/`) and are indexed in [`screenshots/final/`](screenshots/final/README.md).

### Desktop screenshots (5)

| 1 · Describe scene | 2 · Review & generate |
| --- | --- |
| ![Desktop — 1. Describe your scene](screenshots/final/desktop-01-describe-scene.png) | ![Desktop — 2. Review your prompt & generate audio](screenshots/final/desktop-02-review-generate.png) |

| 3 · Video preview & export | Editor (optional) | Compare (optional) |
| --- | --- | --- |
| ![Desktop — 3. Video preview & export](screenshots/final/desktop-03-video-preview.png) | ![Desktop — Editor workspace](screenshots/final/desktop-04-editor.png) | ![Desktop — Compare & export](screenshots/final/desktop-05-compare.png) |

### Mobile screenshots (5)

| Home & Sign In | 1 · Describe scene | 2 · Review & generate | 3 · Video preview & export | Editor (optional) |
| --- | --- | --- | --- | --- |
| ![Mobile — Home](screenshots/final/mobile-01-home.png) | ![Mobile — Describe scene](screenshots/final/mobile-02-describe-scene.png) | ![Mobile — Review & generate](screenshots/final/mobile-03-review-generate.png) | ![Mobile — Video preview & export](screenshots/final/mobile-04-video-preview.png) | ![Mobile — Editor timeline](screenshots/final/mobile-05-editor-compare.png) |

## Final product roadmap

The full two-page final roadmap lives in [docs/ROADMAP.md](docs/ROADMAP.md) ([SceneSoundRoadmapRev (Google Doc)](https://drive.google.com/file/d/13cguAyXC_X4ep5o1FTZ2tUb06OR-X5A9/view?usp=drivesdk)) and summarizes:

1. **Product Motivation & Context:** Addresses search, revision, and decision friction for scenes by keeping prompt revision, editing, and comparison in one footage-linked ideation workspace where filmmakers retain creative control.
2. **Target Users & Problems:** Student, starter, and independent filmmakers plus small creative teams with limited budgets and DAW time who need to express sound intentions, compare options, and refine takes without losing what already works.
3. **Solution & Product Design:** Combines Prototype 1's custom moods and track editing, Prototype 2's feedback-driven revisions, and Prototype 3's A/B comparison into a guided 3-step studio with optional editing and comparison tools.
4. **Metrics & Success:** Tracks adoption, 7-day completion, 30-day retention, A/B comparison engagement, prompt efficiency, median time to preview, playable audio rate, and 1–5 creative fit *(post-capstone evaluation targets; MVP verified preview generation, timing, and playback)*.
5. **Go-to-Market, Risks & Safeguards:** Free beta → freemium creator subscriptions, studio short-film pilots, and per-minute editing-platform API partnerships; mitigated via Firebase ownership checks, pre-export human review, daily generation caps, and pre-commercial licensing checks.
6. **Technical NLP & Media Pipeline:** Local TF-IDF mood/reference retrieval (`12` examples/records), prompt assembly, and rule-based feedback refinement ahead of Stable Audio generation and FFmpeg MP4 preview rendering.

---

## AI integration

SceneSound pairs **local, deterministic NLP** (`mvp/`) with **pretrained frontier-model API synthesis** (Stability AI Stable Audio):

| Component | AI / Technology & Responsibility |
| --- | --- |
| **Reference retrieval (`mvp/nlp.py`)** | `scikit-learn` `TfidfVectorizer` and `cosine_similarity` rank 12 curated sound descriptions (`data/sound_descriptions.csv`). Creators choose which text references to include before spending credits. |
| **Mood suggestion (`mvp/mood.py`)** | Local TF-IDF proximity + rule-based mood detection across 12 labeled scene examples predicts emotional tone and energy without external API calls. |
| **Prompt construction (`mvp/prompts.py`)** | Local templates assemble scene description, mood, audio category, intensity, duration (`5–20s`), exclusions, and selected references into an editable prompt. |
| **Conversational refinement (`mvp/refinement.py`, `mvp/iteration.py`)** | Rule-based natural-language feedback parsing interprets edits (e.g., softer, louder, remove elements) while carrying forward cumulative `keep`/`exclude` preferences across parent-linked versions. |
| **Frontier-model API integration (`mvp/audio.py`)** | Calls Stability AI's **`stable-audio-3`** endpoint (`POST /v2beta/audio/stable-audio/text-to-audio` and `GET /v2beta/audio/results/{generation_id}`) to generate MP3 audio from the creator-approved prompt. |

TF-IDF runs lexical retrieval locally rather than calling a neural semantic model, and mood/revision helpers use deterministic Python rules rather than a second generative language model (no Gemini key is required, and no model fine-tuning is performed). The backend validates the reviewed prompt, verifies project ownership, reserves the user's daily allowance (`SCENESOUND_DAILY_GENERATION_LIMIT`), and records a durable Firestore attempt before calling Stable Audio.

## Technical documentation

- **Architecture:** Browser clients connect over HTTPS to an **Nginx** reverse proxy (`nginx.conf.template`), which routes `/auth/*` to a **FastAPI** authentication gateway (`auth_gateway.py`) and studio routes (`/`) to the **Streamlit** app (`app.py`) on a container web service (`Dockerfile`, `start.sh`). Heavy FFmpeg rendering runs out-of-process on a separate **Render preview worker** (`worker_service.py`, `Dockerfile.worker`) coordinated through Firestore leases and a shared `WORKER_SHARED_SECRET`.
- **Technologies:** Python 3.11/3.12, Streamlit, FastAPI, Uvicorn, Nginx, HTML/CSS/JavaScript (Web Audio API), `scikit-learn` (TF-IDF + cosine similarity), Firebase Admin SDK / Identity Toolkit, Google Cloud Storage, Stability AI Stable Audio 3 REST API, FFmpeg/FFprobe, and Docker.
- **Frontend:** Multi-page Streamlit studio (`app.py`, `studio_pages/`, `ui/`) combined with custom browser components—Web Audio multitrack editor (`editing_workspace/`), synchronized A/B/C/D video switcher (`comparison_player/`), elapsed-time player (`audio_player_frontend/`), and session bridge (`browser_session_frontend/`)—styled uniformly from `static/tokens.css`.
- **Backend:** FastAPI auth gateway (`auth_gateway.py`) and Python backend modules (`firebase_backend.py`, `mvp/generation_jobs.py`, `mvp/generation_usage.py`, `mvp/provider_usage.py`, `mvp/preview_cache.py`, `rate_limits.py`) handle verified `HttpOnly; Secure` session cookies, server-side project ownership (`require_user`, `get_project`, `require_admin`), login/upload/page rate limiting, durable job recovery, and admin usage reporting.
- **Database & Storage:** **Cloud Firestore (Native mode)** stores user profiles, revocable sessions, owner-scoped projects/library/revision history, durable generation attempts (`generation_attempts`), daily UTC usage counters (`generation_daily_usage`), preview render leases (`preview_cache`), and API usage telemetry (`provider_usage_events`). Private **Firebase Cloud Storage** holds uploaded MP4s, generated MP3s, rendered WAVs, and cached MP4 previews (`users/{uid}/projects/{pid}/media/*`), with optional 5-minute direct signed `PUT` staging (`cloud_storage.py`). Both `firestore.rules` and `storage.rules` are deny-all to direct browser clients.
- **APIs:** Stability AI Stable Audio 3 REST API (`POST /v2beta/audio/stable-audio/text-to-audio`, `GET /v2beta/audio/results/{generation_id}`), Firebase Identity Toolkit / Admin API, internal `/auth/*` FastAPI endpoints, and internal worker `/render-preview` & `/health` endpoints.
- **Deployment:** Two containerized services on **Render** (`render.yaml`, `Dockerfile` for web/auth/Nginx + `Dockerfile.worker` for FFmpeg worker) with CI checks (`.github/workflows/gemini.yml`) and twice-hourly health probes (`.github/workflows/live-health.yml`).
- **Supporting Technical Docs:** [Product Requirements (PRD)](docs/PRD.md) · [System Architecture Diagram](docs/ARCHITECTURE.md) · [Architectural Decisions](docs/DECISIONS.md) · [Final Roadmap](docs/ROADMAP.md) · [Firestore Setup & Backups](docs/FIRESTORE_SETUP.md) · [User Flow](docs/USER_FLOW.md) · [Hosted Acceptance Results](docs/ACCEPTANCE_RESULTS.md).

## Repository structure (Source code & supporting files)

| Path | Contents |
| --- | --- |
| `app.py` | Final Streamlit entry point and navigation. |
| `studio_pages/` | Home, scene, generation, preview, editor, comparison and revision renderers. |
| `studio_state.py` | Project-scoped scene inputs separated from temporary widget state. |
| `mvp/` | Active local NLP, prompting, iteration, generation, quota and preview-cache modules. |
| `firebase_backend.py`, `firebase_ui.py`, `auth_gateway.py` | Accounts, email verification, password reset, login rate limiting, `HttpOnly` cookie sessions, inline Home project controls and studio sidebar. |
| `browser_session.py`, `browser_session_frontend/`, `rate_limits.py` | Session/reload restoration (`HttpOnly` cookie + `?project=` query sync or `sessionStorage` bridge) and per-user upload / per-visitor page rate limits. |
| `cloud_storage.py`, `media_ui.py`, `audio_metadata.py` | Private file persistence, metadata and saved-file opening controls. |
| `project_state.py`, `project_tools_ui.py`, `project_backup.py` | Saved drafts/history, optimistic concurrency, and backend backup helpers. |
| `generation_ui.py`, `admin_generation_ui.py` | Generation, status, recovery, allowance controls, and admin usage/account dashboard. |
| `audio_catalog.py`, `audio_playback.py`, `audio_player_frontend/`, `media_audio.py` | Available audio records, high-contrast elapsed-time playback and bounded PCM conversion. |
| `media_autosave.py` | Completed media autosave, deduplication and explicit retry after a failed save. |
| `scene_preview.py`, `video_preview_ui.py`, `worker_service.py` | Video inspection, mixing, combined MP4 output and dedicated FastAPI FFmpeg preview worker. |
| `editing_workspace/` | Python editor bridge and complete Web Audio frontend assets. |
| `comparison_ui.py`, `comparison_state.py`, `comparison_player/` | Comparison records, selection, naming, exports, and synchronized A/B/C/D video player. |
| `ui/`, `static/` | Branding, styling, feature assets and public demonstration media. |
| `data/` | The sound-description CSV (`sound_descriptions.csv`) used by local TF-IDF retrieval. |
| `examples/` | Curated prompt, generated-audio, sample-music, footage and comparison examples. |
| `render.yaml`, `Dockerfile`, `Dockerfile.worker`, `nginx.conf.template`, `start.sh` | Render web + worker container deployment and Nginx reverse proxy configuration. |
| [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md) | Project engineering guidelines, security rules, and team PR workflow. |
| `docs/`, `screenshots/` | PRD, architecture, roadmap, prototype index, Firestore setup, acceptance results, and screenshots. |
| `tests/`, `tools/` | Offline/integration test suites, readiness checks, and token-sync utilities. |

`static/tokens.css` is the canonical token stylesheet. After updating it, synchronize the embedded editor copy:

```bash
python tools/sync_editor_tokens.py
```

## Local setup

The repository's CI configuration targets Python **3.11 and 3.12**. FFmpeg and FFprobe must be available on the machine running the app.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
brew install ffmpeg              # macOS; or install ffmpeg/ffprobe on PATH
ffmpeg -version && ffprobe -version
python tools/check_project.py
python -m streamlit run app.py
```

Open the local address printed by Streamlit. Launching locally does not deploy a public website.

## Service configuration

Private studio features use Firebase Email/Password Authentication, Firestore and a private Cloud Storage bucket. Stable Audio generation uses the team's Stability API account.

For local development, configure `.streamlit/secrets.toml` (copied from `.streamlit/secrets.toml.example`). On the **Render deployment** (`render.yaml`), configure the same credentials via environment variables on the web and preview-worker services (`SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1`, `SCENESOUND_WORKER_URL`, `WORKER_SHARED_SECRET`, Firebase secrets, and `STABILITY_API_KEY`).

| Setting | Location | Purpose |
| --- | --- | --- |
| `STABILITY_API_KEY` | Top level | Authenticates provider generation and status requests. |
| `SCENESOUND_DAILY_GENERATION_LIMIT` | Top level or environment variable | Controls new generations per user per UTC day (`4` in production; `0` pauses submissions). |
| `web_api_key` | Under `[firebase]` | Identifies the Firebase project for account registration and sign-in. |
| `storage_bucket` | Under `[firebase]` | Names the private media bucket, without a `gs://` prefix. |
| `service_account_json` | Under `[firebase]` | Supplies server-side Firebase credentials as a JSON string. |

See [release setup](docs/RELEASE_SETUP.md) and [Render cookie guide](docs/HTTPONLY_COOKIE_AUTH.md) for deployment details.

## Generation, recovery & media limits

- **Durable job recovery:** One active generation per project and a configurable UTC daily allowance per user across projects are reserved transactionally in Firestore before calling Stable Audio. Reloading or signing back in resumes polling the saved job ID; uncertain submissions are not automatically repeated, and **Forget pending request** stops app tracking without guaranteeing provider cancellation.
- **Media upload limits:** Generate and Compare accept MP3, WAV, M4A, FLAC, and OGG up to 25 MiB and 30 seconds. Preview accepts MP4 video from 1 to 30 seconds (up to 4096 × 2160 area; Render sets `SCENESOUND_MAX_VIDEO_MB=25`, defaulting to 100 MiB locally).

## Verification

```bash
python tools/check_project.py
python tests/check_merge_dependencies.py
python tools/run_offline_tests.py
node tools/check_browser_session.js
node tools/check_audio_player.js
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

See [release verification](docs/RELEASE_VERIFICATION.md) and [hosted acceptance results](docs/ACCEPTANCE_RESULTS.md) for live Render verification evidence.

## Known limitations

- Footage is not automatically analyzed or synchronized to sound cues, dialogue, or beats.
- The small text reference collection (12 records) and rule-based revision helpers can miss synonyms or complex exclusions; users review prompts before generating.
- Main generations are limited to 5–20 seconds; playback, editor mixes, and video previews cap at 30 seconds without automatic looping.
- Unfinished multitrack editor arrangements remain session-only until **Create version** renders a WAV snapshot.
- Project library and version history lists are bounded; ZIP backup utilities (`project_backup.py`) remain backend-only outside the UI.
- Hosted checks on `main` (`569c6db`) are documented in [docs/ACCEPTANCE_RESULTS.md](docs/ACCEPTANCE_RESULTS.md); offline test suites simulate Firebase, provider, and browser boundaries.

---

## Product evolution: Shared MVP and three prototypes

SceneSound evolved from a single-path shared MVP into three specialized small-group prototypes before merging into the integrated Render production studio (`main`):

1. **[Rev. 1 — Original Shared MVP (`bce9e18`)](https://github.com/selinah66/scenesound/tree/bce9e18):** Core scene description → local TF-IDF text retrieval → prompt template → Stable Audio generation → combined MP4 preview (`app.py`, [historical screenshots](screenshots/)).
2. **[Rev. 2 — Prototype 1 — Annie & Lana (`prototype-1-annie-and-lana`)](https://github.com/selinah66/scenesound/tree/prototype-1-annie-and-lana):** Custom moods with TF-IDF tone/energy suggestions, exclusion checks, per-track prompting, and multitrack timeline editing (`prototype_app.py`).
3. **[Rev. 2 — Prototype 2 — Cici & Beamlak (`prototype-2-cici-and-beamlak`)](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak):** Post-playback conversational revision loop, rule-based feedback parsing, cumulative `keep`/`exclude` preference retention, and parent-linked version history (`app.py`, [Prototype 2 screenshots](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak/docs/screenshots)).
4. **[Rev. 2 — Prototype 3 — Selina & Jamie (`prototype-3-selina-and-jamie`)](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie):** Three-step studio UX, synchronized 2–4 candidate A/B/C/D comparison against shared video footage, and mix controls (`app.py`, [Prototype 3 screenshots](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie/screenshots)).
5. **[Rev. 3 — Integrated Final Product (`main`)](https://github.com/selinah66/scenesound/tree/main):** Merged Prototype 3's studio layout with Prototype 1's prompting/editor and Prototype 2's conversational revisions, hardened with Firebase Auth + verified emails, owner-isolated Firestore/Cloud Storage, direct 5-minute signed uploads, FastAPI + Nginx `HttpOnly` cookie proxy, dedicated FFmpeg preview worker, durable job recovery, and daily rate limits. *(Slide 12 of the Dec 11 deck captured earlier Streamlit Community Cloud hosting; `main` preserves Streamlit for the UI hosted on Render.)* See [docs/PROTOTYPE_INDEX.md](docs/PROTOTYPE_INDEX.md).

## Included examples

| File | Contents and use |
| --- | --- |
| [scenesound_prompt.txt](examples/scenesound_prompt.txt) | Reviewed prompt for a tense rainy city alley at night with distant traffic (`10s`). |
| [scenesound_generated.mp3](examples/scenesound_generated.mp3) | Historical team-supplied generated audio (`~10s`). |
| [scenesound_test.mp3](examples/scenesound_test.mp3) | Existing sample song **Echoes by Scott Buckley** (`~6m 04s`). |
| [scenesound_test_preview.mp4](examples/scenesound_test_preview.mp4) | Nighttime footage combined with sample song (`~68s`). |
| [preview-demo.mp4](examples/preview-demo.mp4) | Synthetic 10s test clip with audio for media tests. |
| [demo_video.mp4](examples/demo_video.mp4) | Silent 10s example footage for Preview & Compare. |
| [demo_audio_A.m4a](examples/demo_audio_A.m4a) | 10s comparison track A and audio-decoding fixture. |
| [demo_audio_B.m4a](examples/demo_audio_B.m4a) | 10s comparison track B and audio-decoding fixture. |

The public Home page plays [home-demo.mp4](static/home-demo.mp4).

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
