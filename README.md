# SceneSound

**Create a soundtrack from a scene description, explore alternatives, and preview the result with your footage.**

TAC 459 · Applied Natural Language Processing and Generative AI · Team capstone

[Open SceneSound](https://scenesound-usc-tac459.streamlit.app/) · [GitHub repository](https://github.com/selinah66/scenesound)

## About the project

SceneSound helps filmmakers explore ambience, sound effects and instrumental music for short scenes. It combines local Python NLP, Stable Audio generation, an audio editor and version comparison in a Streamlit website.

Users describe the sound they want, review an editable prompt, generate audio and combine it with uploaded or example footage. They can revise a soundtrack through written feedback, organize takes by mood and compare different versions against the same scene.

The written description drives generation. Video uploads provide footage for previewing; the app does not automatically analyze their visual content. Editors remain responsible for selecting, synchronizing and mixing final production audio. SceneSound is a student-built application using Stability AI technology.

## Pages and user flow

| Page | Main actions |
| --- | --- |
| **Home** | Explore the features and play a prerecorded scene with sound. |
| **1 · Describe scene** | Enter a scene, mood, audio type and duration. Optionally retrieve sound ideas, then create and edit the prompt. |
| **2 · Generate audio** | Submit a generation, check its status, listen and download. Import existing audio or describe changes for another version. |
| **3 · Preview & export** | Upload an MP4 or select example footage, choose audio, adjust mix settings and download a combined video. |
| **Editor (optional)** | Trim, fade, layer and organize takes. Preview the mix and export audio or video. |
| **Compare (optional)** | Compare up to four versions with the same footage, select a preferred version and save or download it. |

### Accounts and projects

Home is public. Entering the studio opens **Sign in / Create account**, followed by project creation or selection. New accounts receive the client role. Protected operations verify the current identity and project ownership on the server; admin reporting requires a separate application-admin role.

Scene settings, reviewed prompts, revision metadata and mood organization persist with the project. A **Changes saved** indicator appears after successful metadata autosave. Important imported recordings and rendered editor mixes can be explicitly saved to the private project library.

**Advanced project tools → Backup & restore** provides a downloadable project ZIP and backup import. Import creates a new project. Existing online projects are reopened through the project controls. Save failures expose **Retry saving**; conflicting saved revisions require an explicit, confirmed reload.

### Prompting and iteration

Choose a preset or custom mood, an audio category and a generation duration from **5 to 20 seconds**. Optional controls support intensity, emphasis and exclusions. **Find sound ideas** retrieves text descriptions for the user to review and select.

**Create prompt** builds editable instructions. Review them before continuing to Generate audio. After hearing a version, describe what should stay or change, or use a quick suggestion. The app drafts a revised prompt and retains its parent-version relationship. Another audio generation starts only after the user chooses the generation action.

### Editing, mixing and comparison

The editor supports clip trimming, fades, layered tracks, volume, mute/solo, takes and mood bins. **Save version** makes a rendered mix available in the current session; **Save WAV to project** persists it privately. The export menu supports WAV, MP3 and combined MP4 output.

On Preview & export, the soundtrack replaces the original video audio by default. Mix settings can retain original sound, adjust levels and apply an ending fade. These settings affect the rendered video; an original audio-only download retains the source recording.

Comparison supports up to four versions, including existing project recordings and uploads. Its player switches soundtracks at the same scene position. Comparison previews use their own settings and do not inherit the main preview page's mix adjustments.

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
| `firebase_backend.py`, `firebase_ui.py` | Accounts, server sessions, application roles, owned projects and account/project controls. |
| `cloud_storage.py`, `media_ui.py`, `audio_metadata.py` | Private file persistence, metadata and explicit save/open controls. |
| `project_state.py`, `project_tools_ui.py`, `project_backup.py` | Saved drafts/history, autosave recovery and project ZIP backup/import. |
| `generation_ui.py` | Generation, status, recovery and allowance controls. |
| `audio_catalog.py`, `audio_playback.py`, `media_audio.py` | Available audio records, playback and bounded PCM conversion. |
| `scene_preview.py`, `video_preview_ui.py` | Video inspection, mixing and combined MP4 output. |
| `editing_workspace/` | Python editor bridge and complete frontend assets. |
| `comparison_ui.py`, `comparison_state.py` | Comparison records, selection, naming, playback and exports. |
| `comparison_player/` | Shared switching-player Python module and its JavaScript asset. |
| `ui/`, `static/` | Branding, styling, feature assets and public demonstration media. |
| `data/` | The sound-description CSV used by local retrieval. |
| `examples/` | Curated prompt, generated-audio, sample-music, footage and comparison examples. |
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

The app allows one active generation per project and uses a per-user daily allowance across projects. Job IDs and attempt state are stored in Firestore so a user can sign back in and reopen the same project to check the same request. An uncertain submission is not automatically repeated.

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
python check_merge_dependencies.py
```

Run the baseline offline release tests from the repository root:

```bash
python -m unittest -q test_firebase_backend.py test_audio_metadata.py test_audio_reliability.py test_studio_pages.py test_release_backend.py
```

For the broader suite, install development dependencies:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Some tests need Streamlit/Firebase SDKs or local Firebase emulators. A skipped emulator test is not a live-service pass. Offline tests use simulated service/UI boundaries; the audio-reliability checks also exercise real local media conversion where tools are available.

The GitHub Actions workflow at `.github/workflows/gemini.yml` runs SceneSound checks despite its inherited filename. The separate manual live-health workflow checks HTTP liveness. Neither a liveness response nor offline unit tests verifies the full hosted user journey. See [release verification](docs/RELEASE_VERIFICATION.md) for testing scope.

## Known limitations

- Footage is not automatically analyzed or synchronized to sound cues, dialogue or beats.
- The small text reference collection and rule-based revision helpers can miss synonyms, exclusions and intended meaning. Users review prompts and outputs.
- Main generation requests are limited to 5–20 seconds. Prepared playback, the editor and main video previews use up to 30 seconds.
- A soundtrack shorter than the selected preview can leave silence at the end. Automatic looping is not implemented.
- Unfinished multitrack arrangements remain browser/session state. Save rendered mixes privately or download them before logout, project switching or reloading.
- Saved-file lists, history and backup sizes are bounded. Project backups contain saved media and project details, excluding live jobs, unsaved uploads and unfinished editor arrangements.
- Authentication can expire, and service/network failures can interrupt saves or retrieval. Reauthenticate and reopen the owned project as needed.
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
