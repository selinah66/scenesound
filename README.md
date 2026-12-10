# SceneSound — Soundtrack creation and comparison

**TAC 459 · Applied Natural Language Processing and Generative AI · Team project**

SceneSound helps filmmakers describe a scene, draft an editable audio prompt, generate a soundtrack, and compare alternatives against the same footage. It combines the team's Python NLP retrieval code, Stable Audio, Firebase accounts and private project storage, and a Streamlit web interface.

SceneSound is a student application using Stability AI's API. Filmmakers select the final audio and remain responsible for synchronization and production mixing.

- **Website:** [Open SceneSound](https://scenesound-usc-tac459.streamlit.app/) — team-provided deployment link; availability has not been reverified for this update.
- **Repository:** [selinah66/scenesound](https://github.com/selinah66/scenesound)
- **Entry point:** repository-root `app.py`
- **Run:** `python -m streamlit run app.py`
- **Low-cost demo:** sign in and use bundled sample/comparison media without submitting a generation.

## Current capabilities

| Area | Implemented behavior |
| --- | --- |
| Accounts and projects | Sign in/out, edit a display name, and create/open projects owned by the signed-in account. |
| Local NLP | Retrieve optional text references using preprocessing, TF-IDF and cosine similarity across 52 descriptions. This does not train the audio model. |
| Prompt construction | Build, edit and download a prompt from the scene, mood, audio type, duration and selected references. |
| Audio generation | Submit an explicit Stable Audio request, check its saved job, and retrieve the MP3. New requests are blocked while a project has an active job. |
| Recovery and limits | Persist job state in Firestore and enforce a per-user daily generation allowance across projects. |
| Private saved media | Save/reopen audio and video previews through owner-checked server functions. |
| Version details | New generations retain mood, a default version name, provider/attempt IDs, and revision details when supplied. Save a comparison choice to keep its edited name. |
| Video previews | Build an MP4 with soundtrack volume, ending fade and optional original-audio mixing. Matching main-preview renders can reuse the private project cache. |
| Comparison | Load/upload alternatives, filter by recorded mood, inspect up to four versions, switch soundtracks at the same video position, and save a preferred version. |
| Admin reporting | App admins can view generation usage and job activity; admin status does not grant access to another user's private media. |

**Revision integration:** the generation backend accepts a reviewed prompt, revision feedback and a parent-version ID. The active revision interface must pass those values to the shared generation control. This package updates persistence; keep any newer prompting, custom-mood and editing features in your current `app.py`.

## User flow

1. **Sign in** using an account provisioned in this project's Firebase Authentication console.
2. **Create or open a project** from the sidebar. On a phone, open the sidebar first.
3. Optionally **upload an MP4**. Describe the scene and select mood, audio type and duration.
4. Select **Find sound ideas** for optional references, then **Build & edit prompt**. Review all text before generating.
5. Select **Generate audio**, then **Check generation status**. Check the existing request again if it is still pending. Completed audio is saved privately before the job is marked ready.
6. Play/download the audio or build a video preview. Main-preview settings control volume, fade and whether to retain the clip's original sound.
7. In **Compare & choose**, load project soundtracks, upload alternatives or use **Try comparison demo · no credits**. Select versions and build comparison previews.
8. Edit a version's name under **Details & name**, choose it under **Which soundtrack fits best?**, then select **Save choice to project**. Reopen project soundtracks later to restore the saved name, mood and available revision details.

The written description drives generation; uploaded video is used for previewing. Downloaded audio contains the original soundtrack. Main-preview mix settings apply to the exported video.

### Demo without generation credits

Firebase configuration, a valid account and an opened project are still required. Only the Stability generation key is optional for this route.

- **Try sample audio (no API call):** play/download existing music, save it, or preview it with an uploaded clip.
- **Try comparison demo · no credits:** add a saved ten-second clip and two prerecorded tracks to the comparison workspace. Build previews and switch A/B.
- Playing, downloading, saving and previewing do not submit a new generation. Firebase storage/network usage may still apply.

## Setup and local launch

Use Python 3.11 or 3.12. Open Terminal in the repository folder containing `app.py` and `requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead.

Install FFmpeg and ensure both commands work:

```bash
ffmpeg -version
ffprobe -version
```

On macOS with Homebrew, use `brew install ffmpeg` if needed. The hosted app uses `packages.txt` to request the system package.

Configure secrets as described below, then launch:

```bash
python -m streamlit run app.py
```

Open the local URL printed in Terminal. For later sessions, activate the same environment and rerun the launch command. Run from the repository root to preserve package imports and asset paths.

## Firebase and API configuration

The deployment owner must enable Firebase Email/Password Authentication, Firestore and a private Storage bucket. The service account needs appropriate Firestore and bucket object permissions. See [backend setup and role checks](BACKEND_HANDOFF.md) for the existing project configuration and access model.

Create local `.streamlit/secrets.toml`, or enter these settings in Streamlit Community Cloud's secret settings. These are placeholders only:

```toml
STABILITY_API_KEY = "YOUR_STABILITY_KEY"
SCENESOUND_DAILY_GENERATION_LIMIT = 4

[firebase]
web_api_key = "YOUR_FIREBASE_WEB_API_KEY"
storage_bucket = "YOUR_EXACT_BUCKET_NAME_WITHOUT_GS_PREFIX"
service_account_json = '''PASTE_THE_ENTIRE_SERVICE_ACCOUNT_JSON_HERE'''
```

Keep top-level settings above `[firebase]`. Use one `[firebase]` table. Paste service-account JSON inside the triple single quotes; the bucket setting is a name, not a `gs://` URL. Restart Streamlit after changing local secrets.

Create demo users through Firebase Authentication; the app has no self-service registration or password-reset interface. On first sign-in, a profile is created with role `client`. A trusted project operator may assign role `admin` in `profiles/{uid}` for the demo admin account. Application roles are separate from Firebase Console/IAM permissions.

Keep service-account credentials server-side, Storage IAM non-public and direct-client access restricted. Firebase Admin SDK access relies on the Python identity and ownership checks. Never put real keys, passwords or tokens in Git, screenshots, examples or ZIP handoffs.

## Architecture and technical decisions

```mermaid
flowchart TD
    UI["Streamlit interface"] --> AUTH["Verified account and owned project"]
    AUTH --> NLP["TF-IDF references and editable prompt"]
    NLP --> JOB["Firestore job and quota reservation"]
    JOB --> API["Stable Audio API"]
    API --> MEDIA["Private audio and version details"]
    MEDIA --> COMP["Comparison and preferred version"]
    MEDIA --> VIDEO["FFmpeg video preview and cache"]
```

- **NLP:** `mvp/nlp.py` normalizes text and retrieves references by lexical similarity. `mvp/prompts.py` builds an editable template; it is not an LLM call.
- **Generation:** the Stable Audio request is separate from prompt construction. Status checks retrieve the reserved provider ID and do not repeat submission. The local retrieval and prompt-template functions do not call a separate language-model API.
- **Persistence:** Firestore stores accounts' app profiles, projects, jobs, usage and media metadata. Cloud Storage holds media bytes behind owner-checked server functions.
- **Version details:** `audio_metadata.py` defines allowed fields. Descriptive updates preserve the media ID and object path. Older records without details remain readable; unavailable mood/lineage cannot be reconstructed automatically.
- **Previews:** FFmpeg renders media locally on the server. The main preview uses persistent private caching; comparison previews currently use session-local caching and their own full-volume replacement mix.

See [installing version details and connecting revisions](docs/audio-version-details.md) for the changed files, a no-generation test, and the teammate integration example.

| File or folder | Responsibility |
| --- | --- |
| `app.py` | Shared Streamlit entry point and integration of the studio sections. |
| `firebase_backend.py`, `firebase_ui.py` | Identity verification, roles, owned projects and account/project UI. |
| `cloud_storage.py`, `media_ui.py` | Private media storage, metadata updates, saved-file loading and controls. |
| `audio_metadata.py` | Validation and shared naming of audio-version details. |
| `mvp/nlp.py`, `mvp/prompts.py` | Local retrieval and prompt construction. |
| `mvp/audio.py`, `generation_ui.py` | Provider request/status functions and explicit generation controls. |
| `mvp/generation_jobs.py`, `mvp/generation_usage.py` | Recoverable jobs, attempt history, daily limits and guarded reports. |
| `admin_generation_ui.py` | Read-only generation dashboard. |
| `scene_preview.py`, `video_preview_ui.py`, `mvp/preview_cache.py` | FFmpeg rendering, main-preview controls and private preview cache. |
| `comparison_state.py`, `comparison_ui.py`, `prototype3_comparison/` | Version tray, comparison controls and custom switching player. |
| `ui/`, `static/` | Styling, page components and static assets. |
| `data/` | Retrieval descriptions and bundled sample music. |
| `examples/`, `screenshots/` | Saved demo media and documented UI captures. |
| `tests/`, `test_firebase_backend.py`, `test_audio_metadata.py` | Provider, UI, emulator, authorization and metadata regression checks. |
| `archive/` | Earlier application code; not the deployed entry point. |
| `requirements.txt`, `packages.txt` | Python dependencies and hosted system packages. |

## Generation limits and recovery

- The default allowance is **four generations per user per UTC day**, shared across projects. An environment variable or top-level secret named `SCENESOUND_DAILY_GENERATION_LIMIT` changes it; the environment variable wins.
- One active job is allowed per project. Confirmed submission rejections release the app slot. Accepted or uncertain submissions continue to count. These counters are not provider billing statements.
- If checking fails, keep the job and check the same request later. Refreshing or reopening a project does not automatically submit again.
- **Forget pending request** stops tracking; it does not cancel a provider generation or establish a refund. A new request may incur another charge. An unconfirmed submitting reservation cannot be dismissed during its first two minutes.
- Login sessions expire and require signing in again. Saved audio and job records persist; unsaved prompt edits, uploads and comparison-tray state do not.

See [generation infrastructure handoff](docs/member-5-handoff.md) and [contribution summary](MEMBER_5.md) for the record schema and emulator instructions.

## Screenshots

These captures document the earlier shared MVP. They demonstrate the core workflow; their layout/button wording may differ from the merged final interface and they do not show the new metadata fields.

**Figure 1. Pending generation and request recovery.** The request is tracked separately from retrieval and prompt construction.

![Pending generation and recovery controls](screenshots/01-generation-status.webp)

**Figure 2. Completed audio, playback and downloads.** A saved ten-second generated result can be played and downloaded.

![Completed generated audio and download controls](screenshots/02-completed-audio.webp)

**Figure 3. Combined video preview and export.** This earlier capture uses the bundled sample music with the nighttime footage; it is separate from the ten-second generated result.

![Nighttime scene with a combined audio/video preview](screenshots/03-video-preview.webp)

## Testing and known limitations

Run the dependency-free authorization and metadata checks from the repository root:

```bash
python -m unittest -v test_firebase_backend.py test_audio_metadata.py
```

With the application dependencies installed, provider tests use mocked requests:

```bash
python -m unittest discover -s tests -p test_audio.py -v
```

For the complete suite, install `pytest` as a development dependency and run:

```bash
python -m pip install pytest
python -m pytest -q tests test_firebase_backend.py test_audio_metadata.py
```

Firebase integration cases require the local emulators and loopback environment variables described in the [generation handoff](docs/member-5-handoff.md). Skipped emulator tests do not verify live Firebase. Test the hosted URL separately with designated client/admin accounts before presentation; save/reopen and permission checks can use sample media without spending generation credits.

**Verification provenance:** the team previously reported successful hosted sample playback and local Firebase/media flows. In the uploaded-main review, 32 Python files passed syntax checks, 14 offline authorization tests passed, and local retrieval, prompt, comparison-state and actual FFmpeg-render checks passed. After this metadata update, all 27 offline authorization/metadata checks and Python syntax checks passed. No live Firebase operations, hosted-site verification or paid generation were performed for this update. Older handoff test counts refer to those authors' environments, not this update.

Current limits:

- TF-IDF matches vocabulary, can miss synonyms and does not reliably understand negation. Users must review references and exclusions.
- Video content is not automatically analyzed; no automatic cue synchronization or multitrack editing timeline is provided.
- New generation length is 5–20 seconds in the main form. Video previews use the first 1–30 seconds, limited by clip length. Short soundtracks are padded with silence.
- Main-preview mix settings do not currently carry into comparison previews. Comparison uses full soundtrack volume and replaces the original sound.
- Revision metadata is stored when supplied; this update does not implement the feedback/revision form or a custom-mood control.
- The comparison tray and unsubmitted name edits are session-only. Use **Save choice to project** to persist a name, then reload saved project soundtracks to restore it. Older media may have no mood or revision details.
- Saved-file lists show a bounded page, up to 50 records by default, without full pagination. Deletion and automated cleanup are not implemented.
- Audio uploads are limited to 25 MB; video previews to 100 MB. The uploader may accept a larger MP4 before preview validation rejects it.
- External services and media rendering can fail or be slow. Keep downloaded demo outputs and a recorded demonstration available.
- The inherited `.github/workflows/gemini.yml` refers to a missing `generate.py`; replacing it with offline pull-request checks remains a separate task.

## Deployment and team collaboration

Deploy repository-root `app.py` on Streamlit Community Cloud with the existing `requirements.txt`, `packages.txt`, and private host secrets. Share the deployed HTTPS link through a QR code and test it on a phone. The local `localhost` URL is only for the computer running the server.

Keep the shared MVP and three prototype histories accessible for course review:

| Prototype | Exploration | Source branch |
| --- | --- | --- |
| Prompting | Custom mood, prompt enhancement and clarification. | [Annie and Lana](https://github.com/selinah66/scenesound/tree/prototype-1-annie-and-lana) |
| Iteration | Feedback after playback and a revised generation. | [Cici and Beamlak](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak) |
| Comparison | Alternative soundtracks against the same scene. | [Selina and Jamie](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie) |

Use feature branches and pull requests. This README describes the integrated code in this package; prototype links and the deployment are supplied project references, not independently verified live services.

For ZIP handoffs, exclude virtual environments, Git internals, caches, routine uploads/outputs, and real secret files. Provide configuration placeholders instead. Do not upload the original full local folder without checking its contents.

## Demo assets and attribution

The [`examples/`](examples/) folder collects the prompt, generated audio, sample audio, and video test files supplied from one MVP demonstration session. They document both the live-generation route and the sample-audio/preview route.

The saved prompt describes **a rainy city alley at night with distant traffic**, with a **Tense** mood and a **10-second** target duration. It includes a selected reference mentioning steady rain and dripping water, and asks for a cohesive environmental soundscape without added music or intelligible speech unless requested.

| File | What it contains | What it demonstrates |
| --- | --- | --- |
| [`scenesound_prompt.txt`](examples/scenesound_prompt.txt) | The downloaded editable prompt, including the scene, mood, requested duration, selected reference, and constraints. | Local NLP reference selection and prompt construction before generation. |
| [`scenesound_generated.mp3`](examples/scenesound_generated.mp3) | The Stable Audio result supplied by the team for this run: approximately 10 seconds, stereo, 44.1 kHz. | A saved generated result that reviewers can play without making another API request. |
| [`scenesound_test.mp3`](examples/scenesound_test.mp3) | The existing sample recording **“Echoes” by Scott Buckley**, approximately 6 minutes 4 seconds. It is not generated from the saved prompt. | Sample playback and downloads without an API call. |
| [`scenesound_test_preview.mp4`](examples/scenesound_test_preview.mp4) | Approximately 68 seconds of nighttime city-intersection footage at 1920 × 1080, combined with the sample music from `scenesound_test.mp3`. | FFmpeg preview assembly and MP4 export using the test-audio route. This file does not contain the 10-second generated result. |
| [`preview-demo.mp4`](examples/preview-demo.mp4) | A 10-second, 320 × 180 synthetic color-pattern video with an audio track. | A small technical demonstration asset, distinct from the uploaded movie scene and its exported preview. |

**How the files relate:** the prompt and generated MP3 belong to the generation route. The sample MP3 and 68-second test preview belong to the sample-audio route. The color-pattern MP4 is a separate technical demo asset included with the session files.

### Sample-music attribution

The credit below applies to `scenesound_test.mp3` and its use in `scenesound_test_preview.mp4`:

Echoes by Scott Buckley | www.scottbuckley.com.au  
Music promoted by https://www.chosic.com/free-music/all/  
Creative Commons CC BY 4.0  
https://creativecommons.org/licenses/by/4.0/

Retain the original footage’s source and any required attribution when redistributing the video example. The supplied media metadata does not identify that source.

## References

- [scikit-learn: TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn: cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [Streamlit: file uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader)
- [Streamlit: session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)
- [Streamlit: audio playback](https://docs.streamlit.io/develop/api-reference/media/st.audio)
- [Streamlit: download button](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button)
- [Stability AI: text-to-audio API](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [FFmpeg documentation](https://ffmpeg.org/documentation.html)
- [Cloudflare: Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

