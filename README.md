# SceneSound — Prototype 2: Conversational Audio Refinement

- **Project:** SceneSound
- **Prototype:** Prototype 2 — Conversational Audio Refinement
- **Developers:** Cici He and Beamlak
- **Course:** TAC 459 — Generative AI and NLP
- **GitHub Branch (Prototype 2):** [`prototype-2-cici-and-beamlak`](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak)
- **Hosted Deployment:** Not yet deployed (Railway startup files are prepared in the repository, but live hosting has not been provisioned or verified yet).

---

## 1. Project Overview

SceneSound is a Streamlit web prototype designed for filmmakers, student directors, and video editors who need custom soundscapes, sound effects, or instrumental underscores for short video scenes. Instead of searching through generic stock audio libraries, users upload a reference clip (optional), describe the scene in plain language, retrieve relevant sonic reference descriptions, and generate audio tailored to their scene.

In our three-team capstone structure, each pair explores a different interaction stage around a shared baseline MVP (commit `62479f4`):

- **Pair 1** focuses on initial prompt authoring.
- **Pair 2 (our team)** focuses on **conversational audio refinement and multi-round iteration**.
- **Pair 3** focuses on comparing outputs across styles or models.

**Scope distinction:** This branch delivers the **Prototype 2 web application**, offline demonstration mode, live Stable Audio integration, and automated test suite. Overall final-product roadmap deliverables—such as any standalone mobile application, QR-code distribution flow, final pitch demo video, or production multi-user database—are outside Prototype 2 and are not claimed as completed here.

---

## 2. Prototype Objective

The shared MVP baseline supports one-shot generation: a user enters a scene description, retrieves TF-IDF reference descriptions, builds a prompt, and submits one Stable Audio 3.0 job. In practice, generated audio rarely matches a filmmaker's exact pacing, tone, or mix on the first attempt. Rewriting a long, structured prompt from scratch after every listen is slow and often loses details that already worked in the previous take.

Prototype 2 addresses this by turning sound design into an iterative feedback loop:

- **Shared MVP baseline preserved:** Text normalization, TF-IDF + cosine-similarity reference retrieval (`mvp/nlp.py`), initial prompt construction (`mvp/prompts.py`), and non-blocking Stable Audio 3.0 submission/polling (`mvp/audio.py`).
- **Prototype 2 additions:** Natural-language refinement (`mvp/refinement.py`), structured fallback controls and cumulative preference merging (`mvp/iteration.py`), multi-version history with one-click restoration, a browser-side Web Audio waveform and video-sync player (`mvp/studio_player.py`), local cinematic landing visuals (`mvp/studio_theme.py`), and fail-closed API usage safeguards (`mvp/safeguards.py`).

---

## 3. Key Features

- **Conversational Feedback Interface:** Users can type plain-English instructions (such as *"Make the rain softer and remove sirens"*) or click quick-suggestion buttons to draft a revised prompt.
- **Cumulative Preference Retention:** Adjustments across rounds (intensity, pacing, tone, spatial tags, elements to keep, and elements to exclude) are merged via `merge_preferences()` so earlier constraints are carried forward unless explicitly overridden.
- **Revised Prompt Generation:** `build_revised_prompt()` updates duration and replaces the previous revision-guidance block cleanly rather than stacking contradictory instructions.
- **Version History and Restoration:** Every generated or demo soundtrack is stored as a numbered version (`v1`, `v2`, ...) with its prompt, parent version link, and preference snapshot. Users can switch between versions in one click, inspect prompts, download individual MP3s, export a Markdown iteration log, and restore an earlier version to branch a new refinement from it.
- **Soundtrack Preview and Comparison:** A custom HTML5/Web Audio component decodes MP3 bytes in the browser to render a 72-bar clickable waveform and optionally sync playback with an uploaded video clip (up to 25 MB inline).

---

## 4. User Flow

1. **Optional Video Upload & Scene Setup:** Upload an `.mp4`, `.mov`, or `.m4v` clip (pure-Python metadata parsing extracts format, size, and MP4/MOV duration), enter a scene description, and choose mood, audio type (`Ambience`, `Sound effect`, or `Instrumental music`), and duration (`5–20` seconds).
2. **TF-IDF Reference Retrieval:** Click **Find matching references** to rank entries from `data/sound_descriptions.csv` using TF-IDF unigrams/bigrams and cosine similarity, then select relevant textures.
3. **Prompt Review & Initial Generation:** Optionally inspect or edit the drafted prompt, then click **Generate Soundtrack** to create `v1`.
4. **Listen & Evaluate:** Play `v1` in the Soundtrack workspace using the waveform player (synced with the uploaded clip when under 25 MB).
5. **Conversational or Structured Refinement:** Enter a plain-English refinement instruction (or open the secondary structured controls) and click **Interpret changes** to preview the revised prompt and chat summary.
6. **Generate Revised Version:** Click **Generate refined** to produce `v2` linked to `parent_version = 1`.
7. **Compare, Restore, and Export:** Switch between `v1`, `v2`, and later versions, restore an earlier version (rolling back its preference snapshot) to refine in a different direction, download the preferred MP3, or download `scenesound_iteration_log.md`.

### Offline Demo vs. Live Stable Audio Modes

- **Offline Demo (default):** Uses the bundled sample file `data/test_audio.mp3` and the offline rule-based feedback interpreter. It exercises the full UI, TF-IDF retrieval, prompt revision, preference retention, and version history without making any external Stability AI or Gemini API calls. Demo tracks are explicitly labeled as not AI-generated.
- **Live Stable Audio:** Enabled only when switched in the sidebar, `LIVE_GENERATION_ENABLED` is changed to `"true"`, and an authorized `STABILITY_API_KEY` with available credits is configured (along with any optional `INVITE_PASSCODE` and persistent quota storage). Submits asynchronous requests to Stability AI Stable Audio 3.0 and retrieves finished MP3 bytes via a non-blocking **Check status** button.

---

## 5. Screenshots

All screenshots below were captured in **Offline Demo** mode:

1. **Cinematic Landing Page & Scene Setup**  
   Shows the crossfade hero banner, SceneSound branding, Studio Workflow card, Scene Workspace, and Creative Inspiration moodboards.  
   ![SceneSound landing page](docs/screenshots/prototype_2_homepage_ui.png)

2. **Soundtrack Workspace & Waveform Player**  
   Shows the three-column editing layout after loading `v1` in Offline Demo mode, featuring the Web Audio waveform, playback controls, and `Active: v1` badge.  
   ![Soundtrack workspace](docs/screenshots/prototype_2_audio_generation_workspace.png)

3. **Conversational Refinement Panel**  
   Shows a user refinement instruction, the rule-based interpreter response bubble, quick-suggestion buttons, and the editable revised prompt preview.  
   ![Conversational refinement panel](docs/screenshots/prototype_2_audio_iteration_and_revising_workspace.png)

4. **Iterated Version & Version History**  
   Shows `v2` (`Revised from v1`), one-click `v1`/`v2` switching, the wrapped `Prompt used for v2`, the Version History list, and the iteration log download button.  
   ![Iterated version and version history](docs/screenshots/prototype_2_iterated_audio_example.png)

---

## 6. Architecture and Technical Approach

```mermaid
flowchart LR
    UI["Streamlit Studio (app.py)"] --> NLP["TF-IDF Retrieval (mvp/nlp.py)"]
    NLP --> Prompt["Prompt Builder (mvp/prompts.py)"]
    UI --> Gate["Safeguards & Quota (mvp/safeguards.py)"]
    Gate --> Audio["Stable Audio 3.0 API (mvp/audio.py)"]
    UI --> Ref["Feedback Interpreter (mvp/refinement.py)"]
    Ref --> Iter["Preference Merge & Prompt Revision (mvp/iteration.py)"]
    Iter --> UI
    Audio --> Player["Web Audio + Video Sync Player (mvp/studio_player.py)"]
    UI --> Player
```

### Component Interaction

- **Interface (`app.py`, `mvp/studio_theme.py`, `mvp/video_utils.py`):** Manages session state (`audio_versions`, `active_version`, `cumulative_prefs`, `chat_history`, `pending_refinement`), renders the landing view before `v1` and the three-column workspace afterward, inspects uploaded video headers in pure Python, and escapes all chat HTML with `html.escape()`.
- **Feedback Interpretation (`mvp/refinement.py`):**
  - *Rule-based interpreter (default offline path):* `interpret_feedback_rule_based()` uses keyword matching and regular expressions (`_KEEP_BUT_PATTERN`, `_REMOVE_PATTERN`) to map natural-language instructions onto intensity, pacing, tone, spatial tags, `keep`, `change`, and `exclude` fields.
  - *Optional Gemini integration:* `interpret_feedback_with_llm()` calls `google-genai` (`gemini-2.5-flash`) **only** in `Live Stable Audio` mode when `LIVE_GENERATION_ENABLED`, `GEMINI_API_KEY`, `INVITE_PASSCODE` (if configured), and `reserve_llm_access()` all pass. Any error or disabled gate falls back automatically to the rule-based interpreter.
- **Preference Retention & Lineage (`mvp/iteration.py`):** `merge_preferences()` resolves conflicting axes (for example, overriding earlier intensity/pacing/tone or flipping room reverb vs. dry/tight tags, and dropping kept items if later excluded). Each version stores `parent_version` and `preferences_snapshot` so `_restore_version()` rolls back preferences cleanly when branching from an earlier take.
- **Audio Generation & Regeneration (`mvp/audio.py`):** Stable Audio 3.0 (`POST /v2beta/audio/stable-audio/text-to-audio` and `GET /v2beta/audio/results/{id}`) is text-to-audio only. Therefore, **refinement generates a new MP3 from the revised text prompt** rather than editing or remixing the existing audio waveform directly.
- **Browser Player (`mvp/studio_player.py`):** Uses `st.iframe` (with `components.html` fallback) and Web Audio `decodeAudioData` to draw real amplitude peaks and synchronize `<audio>` playback with `<video>` when the clip is at or below 25 MB.

### TAC 459 Course Concepts in Code

| Course Concept | Implementation | Source File |
|---|---|---|
| Text preprocessing & normalization | `preprocess_text()` lowercases, normalizes apostrophes, removes punctuation | [`mvp/nlp.py`](mvp/nlp.py) |
| Regular expressions | Punctuation cleanup (`re.sub`), duration/revision-block replacement, keep/exclude extraction | [`mvp/nlp.py`](mvp/nlp.py), [`mvp/iteration.py`](mvp/iteration.py), [`mvp/refinement.py`](mvp/refinement.py) |
| TF-IDF vectorization & unigrams/bigrams | `TfidfVectorizer(ngram_range=(1, 2), preprocessor=preprocess_text)` | [`mvp/nlp.py`](mvp/nlp.py) |
| Cosine similarity & contextual retrieval | `cosine_similarity(query_vector, document_vectors)` ranks `data/sound_descriptions.csv` | [`mvp/nlp.py`](mvp/nlp.py) |
| Prompt construction & prompt engineering | `build_prompt()` structures initial prompts; `build_revised_prompt()` applies non-contradictory revisions | [`mvp/prompts.py`](mvp/prompts.py), [`mvp/iteration.py`](mvp/iteration.py) |
| Generative AI APIs | Async Stability AI Stable Audio 3.0 REST client + optional Gemini structured JSON parser | [`mvp/audio.py`](mvp/audio.py), [`mvp/refinement.py`](mvp/refinement.py) |

---

## 7. Design Decisions

- **Conversational interface paired with optional structured controls:** Filmmakers naturally describe audio changes in relative terms (*"softer rain," "less cluttered," "more tense"*). A chat-style panel lowers friction while keeping structured sliders/dropdowns available in a collapsible panel for precise overrides.
- **Version history and preference rollback:** Creative iteration is non-linear. Storing `preferences_snapshot` per version lets users audition `v3`, decide `v1` worked better, restore `v1`, and refine into `v4` without `v2`/`v3` preferences leaking into `v4`.
- **Offline Demo mode as default:** Live audio generation consumes paid Stability AI credits and takes 20–60 seconds per run. Defaulting to Offline Demo allows grading, UI verification, and automated `AppTest` runs with zero API cost.
- **Cinematic landing page transitioning to a focused workspace:** Before `v1` is generated, the crossfade hero and inspiration cards communicate the filmmaking use case. Once audio exists, those decorative elements hide so the user can focus on the three-column editing workspace without distractions.

---

## 8. Installation and Setup

### Prerequisites & Dependencies

- **Python:** `3.12` (tested on Python `3.12.1`)
- **Packages (`requirements.txt`):**
  - `streamlit>=1.40,<2` (tested on `1.67.0`)
  - `scikit-learn>=1.5,<2`
  - `requests>=2.32,<3`
  - `numpy>=1.26,<3`
  - `scipy>=1.13,<2`
  - `google-genai>=1.0,<2`

### Local Installation & Launch (Offline Demo — No API Keys Required)

Run from the `scenesound/` repository root:

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py --server.port 8502
```

Open `http://localhost:8502`. The app opens in **Offline Demo** mode automatically.

### Optional Live Configuration

Live Stability AI generation requires changing `LIVE_GENERATION_ENABLED` to `"true"` and providing an authorized `STABILITY_API_KEY` with available Stability AI credits. `GEMINI_API_KEY` is optional; without it (or in Offline Demo), the rule-based interpreter handles all refinement requests. Note that live Gemini interpretation has not yet been tested against the live Gemini API.

For local development, copy [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) to `.streamlit/secrets.toml` (git-ignored) and fill in your values:

```toml
LIVE_GENERATION_ENABLED = "false"
STABILITY_API_KEY = "sk-your-stability-api-key"
INVITE_PASSCODE = "your-team-passcode"
GEMINI_API_KEY = ""
QUOTA_STORAGE_DIR = ""
```

For environment-variable configuration (such as Railway), see [`.env.example`](.env.example) and [`docs/deployment.md`](docs/deployment.md).

### Operating System & Environment Notes

- **macOS / Linux vs. Windows:** `mvp/safeguards.py` uses `fcntl.flock()` for atomic quota locking on macOS/Linux; on Windows (`fcntl` unavailable), file writes still run, but cross-process file locking is skipped.
- **No `ffmpeg` dependency:** Video metadata parsing (`mvp/video_utils.py`) and playback sync (`mvp/studio_player.py`) run in pure Python and browser HTML5, avoiding OS-level binary dependencies.

---

## 9. Testing and Validation

### Automated Offline Test Suite (41 Tests)

Run all unit and Streamlit `AppTest` checks offline (zero live API calls, zero credits spent):

```bash
python3 -m unittest discover -s tests -v
```

- **Result:** **41 / 41 tests passing** (verified after the final UI redesign).
- **Coverage breakdown:**
  - `tests/test_audio.py` (14 tests): Mocked Stability AI `POST`/`GET` contract, validation, timeout non-retry guarantees, and sanitized error handling.
  - `tests/test_iteration.py` (17 tests): Prompt revision, multi-round conflict resolution, rule-based and LLM-fallback interpretation, TF-IDF retrieval + prompt editing + export flow, HTML escaping in chat, quick-suggestion/revised-prompt state sync, one-click version restoration, `Clear session`, and video MIME/25 MB cap checks.
  - `tests/test_safeguards.py` (10 tests): `os.environ` / `st.secrets` fallback with missing `secrets.toml`, `hmac.compare_digest` passcode checks, Offline Demo API isolation, persistent `QUOTA_STORAGE_DIR` survival across simulated restarts, 8-thread concurrent quota reservation, fail-closed behavior on corrupt/unwritable storage, conservative slot retention on `StableAudioError`, and mocked live `v1`/`v2` polling.

### Manual Live API Validation (December 4, 2026)

- **Mocked vs. real testing:** The 41 automated tests mock external HTTP/SDK calls so CI and local checks never spend credits.
- **Live run:** On **December 4, 2026**, we completed manual end-to-end live generation testing using a real `STABILITY_API_KEY` in `Live Stable Audio` mode:
  - Generated initial `v1` audio via Stability AI Stable Audio 3.0.
  - Submitted conversational feedback interpreted by the **rule-based feedback interpreter** (`mvp/refinement.py`) and generated refined `v2` audio via Stability AI Stable Audio 3.0.
  - **Observation:** Both live `v1` and `v2` generations succeeded, but the generated music did not fully match the intended melancholic mood, demonstrating a practical limitation of prompt-based audio generation.
- **Unverified / pending items:** Live Gemini LLM interpretation and live Railway deployment have not yet been executed or verified (Railway startup files and `QUOTA_STORAGE_DIR` support are prepared and covered by offline tests).

---

## 10. Known Limitations

1. **Prompt-to-audio variance:** Generated audio quality and musical/sonic balance may not always match the intended mood on a given take.
2. **Short clip durations:** The UI limits generation duration to `5–20` seconds, which constrains extended musical development.
3. **Regeneration rather than waveform editing:** Refinement produces a new audio file from a revised text prompt rather than isolating or editing stems inside the existing waveform.
4. **Offline Demo audio is static:** Offline Demo mode always loads `data/test_audio.mp3` rather than synthesizing new audio.
5. **Rule-based nuance limits:** When Gemini is disabled or unconfigured, `interpret_feedback_rule_based()` relies on keyword and regex rules and may miss subtle phrasing.
6. **Live API prerequisites:** Live generation requires network access, an active Stability AI API key with credits, and server authorization (`LIVE_GENERATION_ENABLED`).
7. **Session-scoped storage:** Version history and chat history live in Streamlit `session_state` rather than a permanent user-account or cloud project database; refreshing the browser starts a new session (while global API quota counters persist on disk).
8. **Preview-only video sync:** Without `ffmpeg`, synced video/audio playback is browser-side only (not frame-accurate muxed export), and clips larger than 25 MB fall back to the separate Scene Workspace video player.
9. **Single-instance quota locking:** File-backed `fcntl.flock` quota tracking assumes a single server instance rather than multi-replica horizontal scaling.

---

## 11. Project Structure

```text
scenesound/
├── .env.example                      # Example Railway/shell environment variables (placeholders)
├── .streamlit/
│   ├── config.toml                   # Headless server, upload limit, and dark theme settings
│   └── secrets.toml.example          # Example local Streamlit secrets (placeholders only)
├── AGENTS.md                         # Engineering, branch, and security guidelines
├── Procfile                          # Railway/web process start command
├── README.md                         # Prototype 2 documentation
├── app.py                            # Main SceneSound Studio Streamlit application
├── railway.toml                      # Railway deployment and /_stcore/health configuration
├── requirements.txt                  # Python dependencies
├── assets/
│   ├── IMAGE_LICENSES.md             # Attribution and licenses for local scene images
│   └── scenes/                       # Local licensed JPGs for hero slideshow & inspiration cards
├── data/
│   ├── sound_descriptions.csv        # Reference sound corpus for TF-IDF retrieval
│   ├── sound.csv                     # Additional dataset file from shared repo
│   └── test_audio.mp3                # Bundled Offline Demo audio track
├── docs/
│   ├── deployment.md                 # Local, Railway, and spending-safeguard guide
│   ├── screenshots/                  # Offline Demo screenshots for README documentation
│   └── stable_audio.md               # Stable Audio 3.0 integration notes
├── mvp/
│   ├── audio.py                      # Async Stable Audio 3.0 submission & polling
│   ├── iteration.py                  # Feedback normalization, merge_preferences, prompt revision
│   ├── nlp.py                        # Text preprocessing, regex, TF-IDF, cosine similarity
│   ├── prompts.py                    # Initial structured prompt construction
│   ├── refinement.py                 # Rule-based feedback interpreter + optional Gemini fallback
│   ├── safeguards.py                 # Safe config helper, hmac passcode, atomic fail-closed quota
│   ├── stable_audio.py               # Legacy synchronous audio helper (unused by app.py)
│   ├── studio_player.py              # Web Audio 72-bar waveform + browser video sync component
│   ├── studio_theme.py               # Local hero slideshow and creative inspiration gallery
│   └── video_utils.py                # Pure-Python MP4/MOV duration and MIME inspection
└── tests/
    ├── test_audio.py                 # 14 mocked Stable Audio API-contract tests
    ├── test_iteration.py             # 17 iteration, NLP workflow, UI, and player tests
    └── test_safeguards.py            # 10 config, concurrency, fail-closed, and mocked polling tests
```

---

## 12. Attributions and References

- **Audio Generation Technology:** Powered by [Stability AI](https://stability.ai) · Stable Audio 3.0. SceneSound is a student capstone project and is not an official Stability AI product or endorsed partner.
- **Offline Sample Audio (`data/test_audio.mp3`):** *Echoes* by Scott Buckley (`www.scottbuckley.com.au`), promoted via `https://www.chosic.com/free-music/all/`, licensed under [Creative Commons CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Scene Photography Licenses:** See [`assets/IMAGE_LICENSES.md`](assets/IMAGE_LICENSES.md).
- **Additional Documentation:**
  - [`docs/deployment.md`](docs/deployment.md)
  - [`docs/stable_audio.md`](docs/stable_audio.md)
  - [`class_code_reference.md`](class_code_reference.md)
  - [`AGENTS.md`](AGENTS.md)
