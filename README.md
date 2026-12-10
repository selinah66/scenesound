# SceneSound — Shared MVP

For the final integration, start with [Annie’s Member 5 contribution](MEMBER_5.md). See the [technical handoff](docs/member-5-handoff.md) for APIs, Firestore records and QA steps.

**TAC 459 · Applied Natural Language Processing and Generative AI · Team project**

SceneSound helps filmmakers turn a written scene description into an editable audio prompt, generate a soundtrack, and preview it with their footage. The shared MVP combines the team’s Python NLP code with Stable Audio generation in a Streamlit interface.

SceneSound is a student-developed application using Stability AI’s Stable Audio API.

- **MVP entry point:** repository-root `app.py`
- **Repository:** [selinah66/scenesound](https://github.com/selinah66/scenesound)
- **Hosted MVP URL:** [Scenesound Website](https://scenesound-usc-tac459.streamlit.app/)
- **Launch command:** `python -m streamlit run app.py`
- **No-generation option:** retrieve references, build prompts, and play bundled sample audio without an API key.

## Final demo — Member 3 comparison integration

The shared `app.py` now includes **Describe → Review prompt → Generate → Compare & choose**.
This integration starts from main commit `d84ef1b`, including Firebase accounts,
owner-checked project storage, and the shared video-preview controls.

- Completed generations stay in a project-scoped version tray instead of being lost when the next result arrives.
- Open audio from the same saved project records used by the existing library, or add audio uploads.
- Compare up to four versions in two-column cards (stacked on phones), with mood filtering and session display names.
- Build equal-length video previews and switch A/B/C/D at the same playback position using Prototype 3's player.
- Download the chosen audio/video; **Save choice to project** saves audio through the shared storage API and records its media ID on the project. Video saving uses the existing shared control.
- Try the bundled Prototype 3 scene and two prerecorded tracks without generation credits. The Example section now includes scene imagery rather than only a color-pattern demonstration.

### Member 3 demonstration (about 60–90 seconds)

1. Sign in and open a demo project. Choose **Compare** in the navigation.
2. Select **Try comparison demo · no credits**, or load two real saved project soundtracks.
3. Show both version cards and their prompt details. Choose **Build comparison previews**.
4. Play A, then switch to B partway through the scene: the player keeps the scene position.
5. Choose the preferred version, download its soundtrack/video, and use **Save choice to project**.
6. Reopen the project and load saved soundtracks to show that the selected media is retained.

Suggested narration: “My part brings the versions into one workspace. Instead of losing the previous result when we generate again, we can keep alternatives, inspect their prompts, and hear them against the same scene. Switching soundtracks preserves the playback position, so we can compare the same moment. Once we choose a version, we can export it and save it with the project. The layout also stacks the cards on a phone.”

### Integration contract and remaining team handoff

`comparison_ui.remember_completed(project, result)` accepts the existing main-app result dictionary:
`data`, `filename`, `mime`, plus optional `prompt`, `duration`, `source`, `mood`,
`name`, `generation_id`, and `parent_version_id`. Editing components can call the
same hook after producing an edited result. The comparison panel also consumes
Member 1's `st.session_state['audio_versions']` record list, including its
`parent_version` field. These hooks do not merge or replace teammates' separate
prompting, editing, or generation-infrastructure branches.

Saved media continues to use `cloud_storage.list_media/load_media/save_audio`;
no public media URLs are created. Project switching and logout clear the tray
through the existing account flow. Only an explicit save persists the selected
audio; other tray versions and display-name edits remain session-only. The project
stores `preferred_media_id` and `preferred_version_name`. No schema migration is needed.

Validation: 38 automated tests plus 13 subtests passed, including existing backend
authorization tests, project isolation, saved-file loading, selection persistence
calls, preview invalidation, and no generation on comparison reruns. FFmpeg rendered
a real five-second audio/video preview. Browser checks verified A/B switching at
7.28 → 7.32 seconds, desktop cards, a 390-pixel stacked mobile layout, and no horizontal
overflow. Visual testing used a local-only fixture, not a production login bypass.
Live Firebase save/reopen still needs a check in the team's configured deployment;
no live API generation or live cloud writes were performed during these tests.

Run checks with `python -m pytest -q tests test_firebase_backend.py` after installing
`pytest` alongside the existing requirements. Launch the production app with the
unchanged `python -m streamlit run app.py` command. Keep FFmpeg and FFprobe installed.

The copied demo files (`examples/demo_video.mp4`, `demo_audio_A.m4a`,
`demo_audio_B.m4a`) come from the existing `prototype-3-selina-and-jamie` branch;
`static/comparison-scene.jpg` is a frame from that clip. They are saved demo assets,
not newly generated output. Retain any source-media credits required by the team.

## 1. Purpose and intended users

Student filmmakers, independent creators, and editors often need to explore sound ideas before committing to a finished mix. SceneSound provides a simple workflow for describing a scene, finding useful sound references, reviewing an audio prompt, and hearing a generated result in context.

The MVP demonstrates this core question:

> Can local NLP retrieval and an editable prompt help a creator turn a scene description into a useful audio preview?

Users retain creative control over the references and prompt. Editors remain responsible for final sound selection, synchronization, and production mixing.

## 2. Current features

| Feature | MVP behavior |
| --- | --- |
| Optional footage | Upload and display an MP4 clip for visual reference and preview assembly. |
| Scene inputs | Enter a written description, mood, audio category, and requested duration. |
| Local NLP retrieval | Rank sound-description references using TF-IDF and cosine similarity, filtered by audio category. |
| Reference selection | Let users choose relevant descriptions; none are selected automatically. |
| Editable prompt | Build, edit, and download a prompt from the user’s inputs and chosen references. |
| Audio generation | Submit the reviewed prompt to Stable Audio through an explicit generation action. |
| Job tracking | Retain the generation ID and check an existing request without resubmitting it. |
| Playback and download | Play and download completed audio, retaining it across ordinary page interactions. |
| Video preview | Combine an uploaded clip with audio using FFmpeg and download the resulting MP4. |
| Sample audio | Try bundled audio without making a generation request. |

The video is used for display and previewing.

## 3. User flow

### Generate audio for a scene

1. Optionally upload an MP4 clip.
2. Describe the setting and sounds you want. Include constraints such as “no vocals” or “no traffic.”
3. Choose a mood, audio category, and requested duration.
4. Select **Find sound ideas**, review the retrieved descriptions, and choose any useful references.
5. Select **Build editable prompt**. Review and revise the text before submission; download it if useful.
6. Select **Generate audio** to submit the edited prompt to Stable Audio.
7. Check the existing generation’s status until the audio is available. Checking status does not submit a new generation.
8. Play and download the completed audio.
9. If a clip is uploaded, assemble and download a combined video/audio preview.

Changing scene inputs or rebuilding the prompt can clear the previous draft. Download manual prompt edits you want to keep before changing the request. Previously completed audio is retained while a new request is prepared; it should not be mistaken for a result generated from the new inputs.

### Explore without generating

Use retrieval and prompt construction without credentials, or load the bundled sample audio to try playback and downloads. With FFmpeg installed, sample audio can also support local video-preview testing. Sample playback is an existing recording, not a new AI generation.

### What the exports contain

- **Prompt:** the reviewed text prompt.
- **Audio:** the completed generated track or the selected sample recording.
- **Video preview:** the uploaded clip with its original soundtrack replaced by the selected audio. Audio is trimmed or padded to fit the video.

## 4. Interface and design documentation

The interface follows a guided sequence: **Describe → Retrieve → Review prompt → Generate → Preview and download**. Users review both references and prompt text before making a generation request. The sample-audio route allows exploration without generation credits.

### Interface screenshots

These desktop captures show the working shared MVP. The selected images document three distinct stages: tracking a request, reviewing completed audio, and previewing it with footage.

### Figure 1. Generation status and request recovery

After submission, the interface confirms that the request is pending and provides **Check generation status** to retrieve the existing job. The expanded help panel explains that **Forget pending request** dismisses tracking in the project without cancelling generation on Stability AI’s servers. The prompt excerpt above shows the scene, mood, duration, and selected sound reference.

![MVP pending generation with status checking, request-recovery controls, and an excerpt of the editable prompt](screenshots/01-generation-status.webp)

### Figure 2. Completed audio, playback, and download

The completed result appears with an audio player and its requested 10-second length. Users can download the audio or choose **Preview with this audio** to hear it with their footage. **Try sample audio (no API call)** provides an alternative for exploring playback without a new generation.

![MVP completed audio player with download, video-preview, and sample-audio controls](screenshots/02-completed-audio.webp)

### Figure 3. Video preview and export

The uploaded nighttime clip is displayed in a combined video preview with a **Download video preview** button. The supplied 68-second test preview uses the bundled sample music. It demonstrates preview assembly separately from the 10-second generated audio; see the Examples section below.

![MVP combined nighttime video preview with a video download button and sample-audio option](screenshots/03-video-preview.webp)

## 5. Architecture and technical approach

Streamlit coordinates the user interface and session state. Local Python modules retrieve text references and construct a prompt. The Stable Audio integration handles generation, and FFmpeg assembles audio/video previews.

```mermaid
flowchart TD
    UI["Streamlit interface and session state"] --> NLP["TF-IDF reference retrieval"]
    DATA["Sound-description CSV"] --> NLP
    NLP --> PROMPT["Selected references and editable prompt"]
    PROMPT --> API["Stable Audio generation and status checks"]
    API --> AUDIO["Audio playback and download"]
    SAMPLE["Bundled sample audio"] --> AUDIO
    AUDIO --> PREVIEW["FFmpeg video preview"]
    UI --> PREVIEW
    PREVIEW --> EXPORT["MP4 download"]
```

### AI and NLP components

1. **Preprocessing and TF-IDF:** `mvp/nlp.py` loads the description collection and represents its text as weighted term vectors. The same fitted vectorizer transforms the user’s query.
2. **Cosine similarity:** the query vector is compared with reference vectors to rank descriptions within the selected audio category. Users decide which references to keep.
3. **Local prompt construction:** `mvp/prompts.py` combines the original scene, explicit settings, and selected references into an editable template.
4. **Pretrained generation:** `mvp/audio.py` sends the reviewed prompt and a separate duration parameter to Stable Audio, retains the generation ID, and retrieves the completed result.
5. **Media processing:** `mvp/preview.py` uses FFmpeg to combine the selected audio with uploaded footage.

### Technical decisions

| Decision | Reason and tradeoff |
| --- | --- |
| Python and Streamlit | Keep the MVP in one familiar language and web interface; native mobile development is unnecessary for this workflow. |
| TF-IDF and cosine similarity | Demonstrate class NLP concepts with transparent, inexpensive retrieval; vocabulary overlap can miss meaning and synonyms. |
| User-selected references | Give creators control over retrieved ideas; retrieval relevance still requires review. |
| Editable prompt | Preserve human control before generation; input changes may require rebuilding or saving edits. |
| Hosted audio model | Avoid training or running an audio model locally; generation depends on provider access, credits, and response time. |
| Explicit generation button | Prevent ordinary Streamlit reruns from unintentionally submitting generation requests. |
| Generation ID tracking | Check a pending request separately from creating a new one. After a refresh, sign in again if prompted, reopen the project, and choose **Check generation status**. |
| Completed generations | Checking a finished job saves the MP3 privately to the project. Choose **Open completed audio** after reopening the project, or use **Saved project files** for earlier recordings. |
| FFmpeg previews | Produce a downloadable MP4 locally; the host must have the media tools installed. |

### Main files

All paths below are relative to the repository root.

| File or folder | Responsibility |
| --- | --- |
| `app.py` | MVP interface, user actions, session state, playback, and downloads. |
| `mvp/nlp.py` | Load descriptions, preprocess text, compute TF-IDF, and rank references. |
| `mvp/prompts.py` | Construct the editable prompt from inputs and selected references. |
| `mvp/audio.py` | Submit Stable Audio requests and retrieve generation results. |
| `mvp/preview.py` | Assemble video/audio previews with FFmpeg. |
| `data/sound_descriptions.csv` | Text descriptions used for reference retrieval. |
| `requirements.txt` | Python dependencies and version constraints. |
| `packages.txt` | System packages for the Streamlit Community Cloud deployment, including FFmpeg. |
| `screenshots/mvp/` | Labeled MVP interface screenshots embedded in this README. |
| `Examples/` | Prompt, generated result, sample music, and video test assets from the demo session. |

### Data and provenance

The reference CSV contains **text descriptions**. Its required fields are:

| Column | Content |
| --- | --- |
| `id` | Unique reference identifier. |
| `audio_type` | `Ambience`, `Sound effect`, or `Instrumental music`. |
| `description` | Short description of the sound. |

The project documentation maps preprocessing and TF-IDF work to Class 2 sections 2.2 and 2.4 and Class 3 sections 3.1.2 and 3.1. SceneSound adds category filtering, user selection, prompt construction, and interface integration. 

## 6. Setup and local launch

Use **Python 3.11 or 3.12**. Run commands from the SceneSound repository root, which contains `app.py` and `requirements.txt`.

### macOS / Linux

```bash
cd ~/Documents/scenesound
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Windows PowerShell

```powershell
cd path\to\scenesound
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Install FFmpeg for video previews

On macOS with Homebrew:

```bash
brew install ffmpeg
```

On other systems, install FFmpeg using the appropriate system package or official installation guidance. Verify that it is available:

```bash
ffmpeg -version
```

The root `packages.txt` declares system dependencies for Streamlit Community Cloud; installing Python requirements alone does not install the FFmpeg executable locally.

### Launch the MVP

```bash
python -m streamlit run app.py
```

Open the URL printed in Terminal, normally `http://localhost:8501`. For later sessions, activate the existing environment and run this launch command. Do not recreate the environment each time.

## 7. API key and configuration

Local retrieval, prompt construction, and sample playback do not need a key. **Generating new audio requires a valid Stability API key and available credits.**

Create `.streamlit/secrets.toml` inside the repository root:

```toml
STABILITY_API_KEY = "PASTE_YOUR_OWN_KEY_HERE"
```

Restart Streamlit after adding the key. For hosted deployments, configure the secret in the hosting platform’s settings.

Keep `.streamlit/secrets.toml`, `.env`, and `.venv/` excluded from Git and submission archives. Provide placeholder configuration and setup instructions rather than real credentials. A `.env.example` file is documentation; it does not make the app load `.env` automatically.

Each new generation can use provider credits. Playback, downloads, retrieval, and local preview assembly reuse existing assets rather than generating another track. Checking an existing generation ID should use the result/status endpoint, not submit a new generation.

## 8. Sharing and deployment

For temporary access, keep Streamlit running and start Cloudflare Tunnel in a second terminal after installing `cloudflared`:

```bash
cloudflared tunnel --url http://localhost:8501
```

Share the actual HTTPS URL printed by Cloudflare. Both processes must stay running and the computer must remain awake and connected. A new tunnel may have a different address. `localhost` is only accessible on the host computer; a private network address is not a general public demo link.

A public instance with a working API key may let visitors spend the configured credits. Use sample audio and an instance without a live generation key for a no-spend demonstration.

For a persistent website, deploy the root `app.py` to a Python host that supports Streamlit and FFmpeg, install the repository dependencies, and configure secrets on that host. The hosted MVP is linked at the top of this README: [Open SceneSound](https://scenesound-usc-tac459.streamlit.app/). Check current availability before a demonstration or sharing a QR code.

## 9. MVP ownership and prototype development

| Member | Component responsibility |
| --- | --- |
| 1 | NLP preprocessing, TF-IDF retrieval, and reference collection. |
| 2 | Prompt construction and editable prompt handling. |
| 3 | Stable Audio submission, generation tracking, and result retrieval. |
| 4 | Audio playback, download, and result persistence during interactions. |
| 5 | Streamlit integration and desktop/mobile functionality checks. |
| 6 | UI/UX design with Member 5, usability testing, deployment, README, and QR code. |

Use branches and pull requests to review and integrate changes. The shared MVP demonstrates the core workflow; the three pair prototypes explore additional interactions:

| Prototype | Direction beyond the MVP | Source branch |
| --- | --- | --- |
| Pair 1 — Prompting | Custom mood, prompt enhancement, and clarification or editing of requests. | [Annie and Lana](https://github.com/selinah66/scenesound/tree/prototype-1-annie-and-lana) |
| Pair 2 — Iteration | Feedback after playback and a revised generation closer to the user’s intent. | [Cici and Beamlak](https://github.com/selinah66/scenesound/tree/prototype-2-cici-and-beamlak) |
| Pair 3 — Comparison | Two audio versions against the same short video, initially using different styles from the same model. | [Selina and Jamie](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie) |

These links use the branch names that point to the prototype source code.

## 10. Known limitations

- **Lexical matching:** TF-IDF relies on shared vocabulary and can miss synonyms or return unsuitable references. Similarity scores are not probabilities or confidence estimates.
- **Negation:** a query such as “no traffic” may still retrieve traffic descriptions. Users must review references and the final prompt.
- **User-defined mood:** mood is selected explicitly; no sentiment or mood classifier is implemented.
- **No visual analysis:** generated sound follows the written description, not automatically detected events in the footage.
- **Duration:** requested generation duration is not yet validated against the uploaded video’s duration. Preview assembly trims or pads audio to the video.
- **Basic preview:** the original soundtrack is replaced. Dialogue-preserving mixing, cue synchronization, and a multitrack timeline are not implemented.
- **Temporary state:** prompt edits and unsaved footage belong to the session. Generation tracking persists in Firestore. If a submission is interrupted before its provider ID can be recorded, the project keeps the reservation and requires explicit dismissal before a new submission.
- **External generation:** access depends on a valid key, credits, provider availability, and generation time. A failed request or forgotten generation ID does not establish whether the provider cancelled or refunded it.
- **Media dependencies:** local and hosted video export require FFmpeg and compatible media. Rendering can use significant host resources.

## 11. Verification and troubleshooting

**Team-reported testing:** The hosted Streamlit app and sample-audio playback were successfully tested. Common errors are listed below:

| Problem | First check |
| --- | --- |
| `No module named streamlit` | Activate the project environment and install `requirements.txt` with the same Python used to launch the app. |
| `No module named mvp` | Run the launch command from the repository root with the full `mvp/` folder present. |
| Missing API key | Check `.streamlit/secrets.toml`, the exact `STABILITY_API_KEY` name, and restart Streamlit. |
| Generation is pending | Check the existing job’s status rather than clicking Generate again. |
| Preview export fails | Confirm `ffmpeg -version` works and try a short, compatible MP4. |
| Another person cannot open the link | Share the active public HTTPS address, not localhost. Confirm the app and tunnel are running. |

## 12. Examples: files from the demo session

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

