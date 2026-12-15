# SceneSound Product Requirements Document (PRD)

**Project:** SceneSound (USC TAC 459 Fall 2026 · Group 4 Final Capstone)
**Final Presentation Deck:** [TAC 459 Dec 11 Final Deck Group 4.pdf](https://drive.google.com/file/d/1309j1QVWd2ENMGYcYnydTZcGOAXGTqQ5/view?usp=drivesdk)
**Application Entry Point:** `app.py` (Streamlit UI, hosted on Render behind Nginx + FastAPI auth gateway)

## One-Page Plan

- **WHO IT IS FOR:** Student & independent filmmakers, short-form content creators, and audio/video editors who need quick, scene-matched 5–20 second ambience, sound effects, or instrumental beds.
- **THE PROBLEM:** Creators struggle to source or produce fitting short-scene audio without specialized DAW skills, costly licensing, or opaque text-to-audio guesswork, and lack an integrated way to iterate on takes, edit layers, compare alternatives against footage, and export a combined video preview.
- **VERSION 1 DOES:** Public Home with FAQ & demo video; verified Email/Password accounts (client & admin roles) and private Firebase projects; local TF-IDF mood suggestions and text reference retrieval; transparent, editable Stable Audio 3 generation with daily quota caps; rule-based conversational revisions and version history; multitrack editor (WAV/MP3/MP4 export); side-by-side comparison of 2–4 versions against uploaded or example MP4 footage.
- **VERSION 1 SKIPS:** Automatic visual/video-frame audio scoring; public sharing or multi-user live collaboration; native mobile apps; OAuth/social login; payments or subscription billing; audio loops or generations longer than 20s (30s preview cap); UI backup export/import panel.
- **HOW WE KNOW IT WORKS:** Offline regression checks pass (`tools/run_offline_tests.py`), separate client accounts cannot read each other's projects/media, and hosted acceptance checks pass on the live Render deployment ([https://scenesound-jy4e.onrender.com/](https://scenesound-jy4e.onrender.com/), recorded in [docs/ACCEPTANCE_RESULTS.md](ACCEPTANCE_RESULTS.md)).

> **Verification Legend:** This PRD distinguishes **Implemented** functionality (verified in the current codebase), **Known Limitations** (documented constraints or gaps), **Unverified** functionality (requires live Firebase/FFmpeg/browser acceptance testing), and **Proposed Improvements**.

---

## 1. Product Overview and Motivation

**Implemented:** SceneSound helps filmmakers create the right sound for any scene. Describe the mood and AI drafts an editable prompt. Refine it with plain-English feedback, then generate a custom soundtrack with Stable Audio. Upload your clip to preview the audio against your footage, then edit, compare versions, and export. Under the hood, this workspace runs on Streamlit, Firebase (Auth, Firestore, Cloud Storage), local Python NLP, FFmpeg, and the Stability AI Stable Audio API (`mvp/audio.py`).

**Motivation:** Independent filmmakers, student creators, and video editors often struggle to source or produce fitting background ambience, sound effects, or instrumental music for short scenes without specialized audio engineering skills, expensive licensing, or complex DAWs. Existing text-to-audio tools require trial-and-error prompt engineering and provide no integrated way to iterate on takes, edit timelines, compare alternatives against footage, or export a combined video preview.

---

## 2. Target Users and Pain Points

| User Segment | Primary Needs | Current Pain Points |
| --- | --- | --- |
| **Student & Indie Filmmakers** | Fast, scene-matched ambience, SFX, or instrumental beds for 5–20s cuts | Stock libraries are generic; custom scoring is slow/costly; no way to audition audio directly on the clip |
| **Short-Form Content Creators** | Quick mood-driven soundtracks and clean MP4 exports | Prompting AI audio models is opaque; regenerating from scratch loses earlier good elements |
| **Audio/Video Editors (Prototyping)** | Lightweight trimming, fades, layering, and A/B comparison against footage | Switching between separate prompt tools, DAWs, and video editors breaks creative flow |

---

## 3. Product Goals and Value Proposition

SceneSound helps filmmakers create the right sound for any scene—describing the mood to draft an editable prompt, refining it with plain-English feedback, generating a custom soundtrack with Stable Audio, previewing against uploaded footage, editing, comparing versions, and exporting in one studio:

- **Guided Prompting without Guesswork:** Describe the mood and scene so local AI drafts a transparent, editable Stable Audio prompt using TF-IDF reference retrieval before any paid API call occurs.
- **Controlled Plain-English Refinement:** Support post-playback feedback (quick suggestions, structured controls, or plain-English requests) while preserving exclusions and keeping earlier takes intact.
- **All-in-One Preview, Editing, Comparison & Export:** Upload an MP4 clip (or use `examples/demo_video.mp4`) to preview audio against footage, edit tracks, compare 2–4 versions side by side, and export WAV, MP3, or combined MP4 outputs.
- **Private, Durable Workspaces:** Persist projects, prompts, media, and version history per authenticated user in Firebase, with explicit guardrails around paid generation credits.

---

## 4. Core User Journey

**Implemented** across `studio_pages/` (public `home.py`, plus 5 authenticated pages):

1. **Home (`studio_pages/home.py`):** Publicly accessible landing page with workflow overview, feature cards, prerecorded example video (`examples/demo_video.mp4`), collapsible FAQ, and inline Firebase **Sign in / Create account** + project creation/selection.
2. **Step 1 — Describe Scene (`studio_pages/scene.py`):** Enter a written scene description, select or type a mood (with optional local NLP **Suggest a mood**), choose audio type (`Ambience`, `Sound effect`, `Instrumental music`), set duration (`5–20` seconds), optionally adjust intensity/notes and retrieve up to 3 local text references, then click **Create prompt** (no API credit used).
3. **Step 2 — Review & Generate (`studio_pages/generate.py`):** Review and manually edit the composed prompt, or optionally upload/open existing audio without generating. Click **Generate audio** to submit a durable Stable Audio job, play the returned MP3, download it, or prepare a **revision** with structured/natural-language feedback and click **Generate next version**.
4. **Step 3 — Video Preview & Export (`studio_pages/preview.py`, `video_preview_ui.py`):** Upload an MP4 (up to 100 MB), use the example clip, or reopen saved footage; select a soundtrack; adjust preview length (`1–30s`), soundtrack volume, ending fade (`0–5s`), and optional original-audio mix; render and download the combined **MP4**.
5. **Optional — Soundtrack Editor (`studio_pages/edit.py`, `editing_workspace/`):** Trim, fade, layer, and organize clips into mood bins; render and autosave completed **WAV** versions (**Create version**) or export **WAV**, **MP3**, or **MP4**.
6. **Optional — Compare Versions (`studio_pages/compare.py`, `comparison_ui.py`):** Select 2–4 soundtracks (with mood filtering and optional external uploads), build synchronized video previews against the same footage, rename takes, mark a preferred version, and download the winning audio or MP4.

---

## 5. Functional Requirements

| ID | Requirement | Status | Implementation Reference |
| --- | --- | --- | --- |
| **FR-1** | Public homepage with feature summary, example video, FAQ, and auth | Implemented | `studio_pages/home.py`, `ui/components.py`, `firebase_ui.py` |
| **FR-2** | Scene brief form with preset/custom mood, audio type, duration (5–20s), intensity, notes | Implemented | `studio_pages/scene.py`, `mvp/prompts.py` |
| **FR-3** | Local NLP mood suggestion and top-K text reference retrieval | Implemented | `mvp/mood.py`, `mvp/nlp.py`, `data/sound_descriptions.csv` |
| **FR-4** | Transparent, manually editable prompt construction with validation & exclusion checks | Implemented | `mvp/prompts.py`, `studio_pages/generate.py` |
| **FR-5** | Durable Stable Audio job submission, polling, recovery, and optional daily quota cap | Implemented | `mvp/generation_jobs.py`, `mvp/generation_usage.py`, `generation_ui.py` |
| **FR-6** | Iterative revision workflow (quick tags, rule-based feedback parser, preference retention, version history) | Implemented | `mvp/iteration.py`, `mvp/refinement.py`, `studio_pages/revisions.py` |
| **FR-7** | Existing audio upload (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, ≤25 MB, up to 30 seconds) and Project library sidebar | Implemented | `studio_pages/generate.py`, `media_ui.py` |
| **FR-8** | Video upload (MP4 ≤100 MB, 1–30 seconds, up to 4K), FFmpeg audio-video muxing (1–30s), mix controls, and preview cache | Implemented | `video_preview_ui.py`, `scene_preview.py`, `mvp/preview_cache.py` |
| **FR-9** | Multitrack audio editor with mood bins, **create version** (WAV), and WAV/MP3/MP4 export | Implemented | `editing_workspace/`, `studio_pages/edit.py` |
| **FR-10** | Side-by-side comparison of 2–4 soundtracks against shared footage with favorite selection | Implemented | `studio_pages/compare.py`, `comparison_ui.py`, `comparison_player/` |
| **FR-11** | Customizable download filenames that preserve actual file extensions | Implemented | `download_ui.py` |

---

## 6. Non-Functional Requirements

- **Security & Access Control (Implemented, live IAM Unverified):** Server-side Firebase token verification, revocable session records, owner-checked Firestore project reads/writes, private Cloud Storage media paths, optimistic write preconditions (`ProjectConflict`), and same-tab `sessionStorage` auth bridge (`browser_session.py`) that never stores passwords, refresh tokens, or API keys.
- **Cost Safety (Implemented):** Zero paid API calls during prompt construction, NLP retrieval, mood suggestion, playback, editing, comparison, or video previewing; explicit **Generate audio** / **Generate next version** trigger only; configurable `SCENESOUND_DAILY_GENERATION_LIMIT` (`mvp/generation_usage.py`).
- **Reliability & Autosave Clarity (Implemented):** Durable generation job state (`pending`, `submitting`, `uncertain`, `ready`, `failed`) provides duplicate-request protection and reduces the risk of accidental duplicate charges; autosave status distinguishes saved project metadata from session-only unfinished timeline edits.
- **Usability & Accessibility (Implemented):** Responsive CSS (`ui/studio.css`, `static/tokens.css`), reduced-motion media query support, accessible audio transport controls (`audio_playback.py`), and consistent sidebar ordering across all studio pages.
- **Performance (Known Limitation):** Media conversion and FFmpeg rendering execute on the app server CPU/memory; repeated identical previews are mitigated by `mvp/preview_cache.py`.

---

## 7. AI / NLP Technical Approach

All NLP and prompt-engineering features run locally and deterministically in Python without external LLM calls:

1. **Text Reference Retrieval (`mvp/nlp.py`):**
   - Loads 12 curated sound descriptions from `data/sound_descriptions.csv` (`4` Ambience, `4` Sound effect, `4` Instrumental music).
   - Normalizes text via `preprocess_text()` (lowercasing, normalizing apostrophes, replacing punctuation with spaces while preserving digits/stop words).
   - Filters candidates by `audio_type`, vectorizes descriptions with `TfidfVectorizer(ngram_range=(1, 2), stop_words=None)`, and ranks matches via `cosine_similarity`, returning up to `top_k=3` references with score `> 0`.
2. **Mood Suggestion (`mvp/mood.py`):**
   - `suggest_point()` fits a cached `TfidfVectorizer(stop_words="english", sublinear_tf=True)` over 12 labeled scene-emotion examples mapped to `[tone, energy]` coordinates in `[-100, +100]`.
   - `suggest_mood_from_scene()` combines explicit regex-matched mood cues (`_STATED_MOOD_PATTERNS`) with the TF-IDF tone/energy quadrant to recommend one of five presets (`Tense`, `Calm`, `Melancholic`, `Joyful`, `Urgent`).
3. **Prompt Construction & Validation (`mvp/prompts.py`):**
   - `analyze_scene_direction()` extracts exclusions (`no`, `without`, `exclude`, `avoid`, `omit`, `don't add/include/use`) and flags brief descriptions or category conflicts (e.g., asking for `no music` when `Instrumental music` is selected).
   - `build_prompt()` assembles format framing, mood, performance quality (from `PERFORMANCE_QUALITIES` by audio type and intensity `0–2`), scene description, optional enhancement notes, selected reference descriptions, and target duration.
   - `validate_prompt()` enforces non-empty text, `MAX_PROMPT_LENGTH = 10000`, `5–20`s duration, and warns on unresolved placeholders.
4. **Conversational Feedback & Preference Retention (`mvp/refinement.py`, `mvp/iteration.py`):**
   - `interpret_feedback_rule_based()` maps natural-language feedback (e.g., `"softer"`, `"more intense"`, `"keep the rain but remove traffic"`) to structured adjustments (`intensity`, `pacing`, `tone`, `tags`, `keep`, `exclude`) without an external LLM.
   - `merge_preferences()` and `build_revised_prompt()` carry forward cumulative `keep` / `exclude` constraints and append a structured `Revision guidance from playback feedback:` block while preserving parent version lineage.
5. **Generative Audio Synthesis (`mvp/audio.py`):**
   - Sends the reviewed prompt and duration to Stability AI's Stable Audio API (`/v2beta/audio/stable-audio/text-to-audio`, MP3 output) under `mvp/generation_jobs.py` job tracking.

---

## 8. MVP and Three-Prototype Development Journey

1. **Shared MVP:** Established the core end-to-end pipeline: written scene description → local TF-IDF reference retrieval → prompt assembly → Stable Audio generation → basic video preview.
2. **Prototype 1 (Prompting, Editing & Mood Organization):** Explored enhanced prompting, custom mood expression, scene-direction clarification/exclusion checks, intensity/performance qualities, mood-based organization, and soundtrack editing capabilities (such as trimming, fades, and volume adjustment).
3. **Prototype 2 (Conversational Iteration & History):** Explored post-playback conversational refinement, deterministic feedback interpretation, cumulative preference retention (`keep` / `exclude`), revised prompt composition, and version history tracking.
4. **Prototype 3 (A/B Comparison & UX):** Explored side-by-side audio comparison against the same video clip, mix settings (volume, fade, original audio retention), and a streamlined studio visual interface.

---

## 9. Final Product Selection and Rationale

- **Foundation Selected:** **Prototype 3** was selected as the UI and workflow foundation because its visual layout, three-step studio framing, and video-context playback were most consistent with the original MVP while providing the cleanest UX for creators.
- **Integrated Features:**
  - From **Prototype 1:** Local TF-IDF mood suggestion (`mvp/mood.py`), intensity/performance qualities and exclusion analysis (`mvp/prompts.py`), custom mood entry (`studio_pages/scene.py`), and editor mood bins.
  - From **Prototype 2:** Conversational rule-based feedback (`mvp/refinement.py`), cumulative preference retention and revised prompts (`mvp/iteration.py`), and durable version history (`studio_pages/revisions.py`).
  - From **Prototype 3:** Synchronized multi-track comparison against shared footage (`studio_pages/compare.py`, `comparison_ui.py`) and local FFmpeg video previewing (`video_preview_ui.py`).

---

## 10. Success Metrics

### Technical & Operational Metrics (Implemented / Testable)
- **Offline Functional Reliability:** All offline unit and UI-boundary regression tests (`tools/run_offline_tests.py`) pass without live API calls.
- **Cost Containment:** Zero unintended API calls during scene drafting, NLP retrieval, prompt editing, playback, editing, or video previewing.
- **Workflow Completion (Target for Hosted Acceptance):** Authenticated users can complete Home sign-in → Step 1 prompt creation → Step 2 generation/existing audio → Step 3 MP4 preview export, plus optional Editor and Compare flows, with persisted project state across same-tab reloads.

### Proposed Product Evaluation Metrics (Not Yet Measured)
The following metrics are proposed for post-launch evaluation and have **not** been measured in the current capstone release:
- **Seven-day project completion rate:** Percentage of new projects resulting in a selected soundtrack or exported preview within 7 days.
- **Adoption and 30-day retention:** Active creator adoption and 30-day return rate.
- **Median time from scene entry to first playable preview:** End-to-end time from Step 1 scene input to a playable audio or video preview.
- **Generation success rate:** Percentage of generation requests returning playable audio.
- **Comparison engagement:** Usage of Compare among projects with multiple takes.
- **User-rated soundtrack fit:** Average user rating of soundtrack fit on a 1–5 scale.

---

## 11. Current Limitations and Risks

Verified against the current repository and [root README](../README.md#known-limitations):

1. **No Automatic Video Analysis (Implemented Behavior / Limitation):** SceneSound does not inspect video frames; all audio generation depends solely on the written scene description and user controls.
2. **Small Curated Reference Corpus:** `data/sound_descriptions.csv` contains 12 illustrative text records (`4` per category). TF-IDF lexical matching can miss synonyms or complex phrasing.
3. **Rule-Based NLP & Revision Parsing:** Mood suggestion and conversational feedback use local heuristics/regexes rather than a separate LLM. Multi-item exclusions without commas (e.g., `"no vocals or traffic"`) are captured as a single exclusion phrase rather than split into separate items, though the full text remains in the prompt.
4. **External System Dependency (FFmpeg / FFprobe):** Audio format conversion (including MP3/M4A/OGG/FLAC playback normalization and editor exports) and MP4 video previewing require `ffmpeg` and `ffprobe` on `PATH` (`packages.txt`). Environments without FFmpeg cannot render video previews or convert uploaded audio.
5. **Duration & Mix Boundaries:** Audio generation is bounded to `5–20` seconds; video previews are capped at `30` seconds. Shorter audio leaves silence at the end of longer previews; original clip audio is replaced unless explicitly enabled in preview settings.
6. **Session-Only Unfinished Editor State:** Unrendered multitrack timeline edits and **Keep alternative take** selections live in browser/session state until **Create version** is clicked or the mix is exported.
7. **UI Scope & Unpaginated Lists:** Project library and version history are bounded and unpaginated; developer ZIP backup/restore helpers exist in backend modules (`project_backup.py`) but are intentionally omitted from the active UI (`docs/ACCEPTANCE_RESULTS.md`).
8. **Hosted Acceptance Scope:** Live desktop/mobile walkthrough scenarios on `main` (`569c6db`) are recorded in [docs/ACCEPTANCE_RESULTS.md](ACCEPTANCE_RESULTS.md); automated offline suites simulate Firebase/provider boundaries without spending live credits.
9. **Unwanted or Harmful Audio Reporting (Proposed Future Safeguard):** Creators currently mitigate off-brief or unwanted takes by reviewing prompts before generation and previewing audio against footage before export; a dedicated report flow for harmful or biased audio outputs is planned for post-capstone releases.

---

## 12. Acceptance Criteria

1. **Public Homepage & FAQ:** Signed-out visitors can view the homepage, play `examples/demo_video.mp4`, expand all four FAQ items (credits, autosave, video analysis, downloads), and access Sign in / Create account without exposing private project data.
2. **Prompting & No-Credit Drafting:** Creating, editing, and refining prompts on Steps 1–2—including mood suggestion and reference retrieval—executes locally with zero Stable Audio API calls.
3. **Durable Generation & Quota Enforcement:** Generating audio requires explicit user confirmation, respects `SCENESOUND_DAILY_GENERATION_LIMIT` when set, and tracks pending/ready/failed jobs for duplicate-request protection and reduced risk of accidental charges.
4. **Persistence & Isolation:** Project metadata, generated/uploaded media, and completed editor versions persist per owner in Firebase; unfinished timeline edits and session-only states are clearly distinguished.
5. **Export Formats:** Users can download generated audio (`.mp3`), uploaded audio (original format), edited audio (`.wav` / `.mp3`), and combined video previews (`.mp4`) with customizable filenames.
6. **Offline Verification:** `tools/run_offline_tests.py`, `tools/check_project.py`, and `tests/check_merge_dependencies.py` pass on the submission branch.
