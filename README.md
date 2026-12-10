# SceneSound — Create a soundtrack for your scene

> **Integrated release update:** Account creation, top-right account access,
> saved project drafts/history/preferences, persistent mood bins, source-footage
> saving/reopening, backup/restore and PR checks are included. Start with
> [release setup](docs/RELEASE_SETUP.md), [team checks](docs/TEAM_DEMO_CHECKLIST.md)
> and [live acceptance results](docs/ACCEPTANCE_RESULTS.md). Keep existing private
> Streamlit Secrets; no credentials are included in the distributed source ZIP.


**TAC 459 · Applied Natural Language Processing and Generative AI · Team project**

SceneSound turns a written scene description into an editable audio prompt, generates a soundtrack with Stable Audio, and combines it with a video for preview and export. Soundtrack editing and version comparison are optional tools.

- **Website:** [SceneSound](https://scenesound-usc-tac459.streamlit.app/) — team-provided deployment; current availability must be checked before the demo.
- **Repository:** [selinah66/scenesound](https://github.com/selinah66/scenesound)
- **Entry point:** `app.py`
- **Run:** `python -m streamlit run app.py`

## Pages and user flow

| Page | What users do |
| --- | --- |
| **Home** | Explore features and watch an example video with a prerecorded soundtrack. No sign-in or project lookup is required. |
| **1 · Describe scene** | Enter scene, mood, audio type and length. Optionally retrieve text references. Create and review an editable prompt. |
| **2 · Generate audio** | Submit/check a generation, play and download the audio, or select existing saved/uploaded audio. |
| **3 · Preview & export** | Upload footage or choose Use example video, select a soundtrack, combine audio + video and download the final MP4. |
| **Optional: Soundtrack editor** | Trim/fade/layer clips, adjust volume, mute/solo and mood bins. Save a mix version, preview it with video or download audio. |
| **Optional: Compare versions** | Hear alternatives against the same scene and download the selected audio or combined-video preview. |

The main flow is **Describe → Generate audio → Preview & export**. Features appear on Home, not below each studio page. Separate prompt-review pages, prompt downloads and the old sample-music buttons have been removed from the main interface.

Sign in when entering a studio page. Use the shared sidebar to create/open an owned project or retrieve Saved project files. The written description drives audio generation; footage is not automatically analyzed.

### Scene settings and prompt review

Scene settings are grouped in a form. Dragging the duration slider does not rerun the app or call a model. Choose Create prompt to apply the settings; the page scrolls to its editor. Rebuilding replaces manual prompt edits. The final reviewed text is kept when navigating to Generate audio.

TF-IDF/cosine similarity retrieves optional references from 12 text descriptions in the supplied CSV. This local NLP code demonstrates class concepts; it is not audio-model training or semantic understanding. Users must review matches and exclusions.

### Audio and video

Previewing combines two inputs: **a chosen audio file and a chosen video clip**. Choose Combine audio + video to render one MP4 with sound. Download final video exports that render. This does not submit another AI request.

The example footage by itself is silent. Home instead shows `static/home-demo.mp4`, a locally assembled example with a real audio track. Use example video on Preview & export selects the original footage for combining with the user's chosen soundtrack.

Main playback and the editor prepare complete 44.1-kHz stereo PCM WAV previews locally using FFmpeg. The editor embeds those audio bytes rather than relying on temporary audio URLs. Its PCM decoder avoids native AAC codec dependence, and uploaded files can fall back to server conversion. Audio-only downloads retain the original file, except for deliberately rendered editor mixes.

Audio playback previews and the editor use up to the first **30 seconds**. Original audio downloads retain the complete source. Native playback controls have a larger, higher-contrast grey/black treatment. Browser/system mute and volume settings still apply.

### Editing and saved versions

Save version retains a completed mix in the current session and makes it available for preview/download below the editor. Save WAV to project persists it privately. Add to comparison sends it to the comparison tray. The editor's Export menu also prepares audio-only or combined MP4 downloads.

Saved audio can retain `mood`, `version_name`, `feedback`, `parent_version_id`, `generation_id` and `attempt_id`. Choose Save choice to project to persist an edited comparison name. Updates preserve the saved-media ID and private storage path. Older files with no metadata remain readable; missing historical details cannot be inferred.

Scene inputs, reviewed prompts and uploaded footage are separated from temporary widget state. The editor remains mounted across private studio pages and pauses while hidden. Home, logout, project switching, full reloads and the admin-only screen can end an unsaved browser timeline. Save important mixes privately or download them first.

## Local setup

Use Python 3.11 or 3.12. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. Install FFmpeg and verify `ffmpeg -version` and `ffprobe -version`; on macOS with Homebrew, `brew install ffmpeg` provides both. The hosted app uses the existing `packages.txt`.

Configure private secrets, then launch:

```bash
python -m streamlit run app.py
```

The runtime uses the existing requirements. Install `requirements-dev.txt` as well when running pytest or contributing PR checks.

## Firebase and API configuration

Home is public. Studio features require configured Firebase Email/Password Authentication, Firestore and a private Storage bucket. Users are provisioned in Firebase Authentication; there is no self-registration interface.

Create `.streamlit/secrets.toml` locally or enter the equivalent host secrets. These are placeholders only:

```toml
STABILITY_API_KEY = "YOUR_STABILITY_KEY"
SCENESOUND_DAILY_GENERATION_LIMIT = 4

[firebase]
web_api_key = "YOUR_FIREBASE_WEB_API_KEY"
storage_bucket = "YOUR_BUCKET_NAME_WITHOUT_GS_PREFIX"
service_account_json = '''PASTE_THE_ENTIRE_SERVICE_ACCOUNT_JSON_HERE'''
```

Keep top-level settings above `[firebase]`. The privileged service account stays server-side and needs appropriate Firestore and bucket permissions. Bucket IAM/direct-client rules remain private. App admins are assigned by a trusted operator through the profile role; application roles do not grant Cloud Console access or another user's private media.

Never commit or ZIP real credentials. Keep `.streamlit/secrets.toml`, environments, uploads, generated outputs, caches and Git internals out of handoff archives.

## Architecture and file map

Streamlit routes public Home separately from authenticated studio pages. The server verifies identity and project ownership before protected operations. Firestore stores project/media metadata, job progress and usage; Cloud Storage holds private media bytes. Stable Audio is called only through an explicit generation action. FFmpeg handles local audio conversion and video rendering.

| File/folder | Responsibility |
| --- | --- |
| `app.py`, `studio_pages/`, `studio_state.py` | Public/private routing, three main steps, optional tools and persistent session inputs. |
| `audio_catalog.py`, `audio_playback.py`, `media_audio.py` | Audio selection, session-only playback caching and bounded WAV preparation. |
| `mvp/nlp.py`, `mvp/prompts.py` | Local text retrieval and editable prompt construction. |
| `generation_ui.py`, `mvp/audio.py`, `mvp/generation_jobs.py`, `mvp/generation_usage.py` | Explicit requests, durable jobs, quota reservation and operational reporting. |
| `firebase_backend.py`, `firebase_ui.py` | Accounts, roles, owned projects and session cleanup. |
| `cloud_storage.py`, `media_ui.py`, `audio_metadata.py` | Owner-checked file persistence, saved metadata and library controls. |
| `scene_preview.py`, `video_preview_ui.py`, `mvp/preview_cache.py` | Combined MP4 generation, mix settings and private preview cache. |
| `editing_workspace/` | Existing multitrack editor, PCM decoding, conversion fallback, version/save/compare/export actions. |
| `comparison_ui.py`, `comparison_state.py`, `prototype3_comparison/` | Version selection, switching player and selected exports. |
| `ui/`, `static/`, `examples/`, `screenshots/` | Branding, complete frontend assets, demonstration media and earlier UI evidence. |
| `docs/studio-flow-update.md` | Installation, changed files and acceptance checks for this update. |

The API continues to accept parent-version IDs and feedback, but the uploaded main did not include a complete feedback-to-new-generation interface. This update fixes flow/playback and retains that integration contract.

## Generation recovery and usage

The default allowance is four generations per user per UTC day across projects. Set `SCENESOUND_DAILY_GENERATION_LIMIT` in the environment or top-level secrets to change it; the environment wins. One active generation is allowed per project. Confirmed submission rejection releases the app slot; accepted/uncertain submissions continue to count. App usage is not a billing statement.

Refresh/reopen a project to check its saved request. Forget pending request stops tracking, not provider execution or charges. New requests are explicit and may incur another charge. Main preview output can reuse a private cache. Admin reporting remains guarded by the server's current role check.

## Screenshots

These captures document the earlier shared MVP. The latest Home/three-step flow and optional editor differ from these historical screenshots.

**Figure 1. Generation status and recovery.**

![Pending generation and recovery](screenshots/01-generation-status.webp)

**Figure 2. Completed audio, playback and download.**

![Completed generated audio](screenshots/02-completed-audio.webp)

**Figure 3. Combined video preview and export.**

![Nighttime scene with audio/video preview](screenshots/03-video-preview.webp)

## Testing and limits

The integrated backend release passed **66 offline unit checks**, **32 source/asset/readiness checks**, JavaScript syntax checks, and a local NLP smoke check. See [release verification](docs/RELEASE_VERIFICATION.md) for the exact scope and remaining live checks.

```bash
python -m unittest -v test_firebase_backend.py test_audio_metadata.py test_studio_pages.py test_audio_reliability.py
```

The earlier UI baseline passed **47 local checks**, covering authorization, metadata, routing/forms, audio selection, real FFmpeg MP3/AAC conversion, a non-silent home example and JavaScript PCM decoding with native AAC disabled. Python and JavaScript syntax checks passed. Node/FFmpeg checks skip when those tools are absent. Routing tests substitute the Streamlit boundary; they are not an end-to-end browser or live Firebase test.

No live credentials or paid generation were used. Streamlit/Firebase packages could not be installed in this environment and Chromium could not launch. Verify playback, scrolling, player contrast and mobile layout in the real app before presentation.

Current limits: the editor and playback preparation are limited to 30 seconds; generation length in the main form is 5–20 seconds. Saved-file lists are bounded without full pagination. A user's unsaved multitrack timeline is session-only; submitted scene inputs, prompt drafts, revision history/preferences and mood organization persist through the new project-state layer. FFmpeg conversion/rendering can take time. Some source-code branches and historical handoffs describe earlier checkpoints; their reported test counts are separate from these checks. The inherited Gemini workflow has now been repurposed as the SceneSound PR test workflow; see the release setup guide.

For a no-credit check: enter an existing project, upload/open saved audio on Generate audio, choose the example video on Preview & export, combine/download it, then test the optional tools. Home's example can also be watched without signing in.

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
- [Streamlit: native page navigation](https://docs.streamlit.io/develop/api-reference/navigation/st.navigation)
- [Streamlit: widgets across pages](https://docs.streamlit.io/develop/concepts/multipage-apps/widgets)
- [Streamlit: session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)
- [Streamlit: audio playback](https://docs.streamlit.io/develop/api-reference/media/st.audio)
- [Streamlit: download button](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button)
- [Stability AI: text-to-audio API](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [FFmpeg documentation](https://ffmpeg.org/documentation.html)
- [Cloudflare: Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

