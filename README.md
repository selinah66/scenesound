# SceneSound — Prototype 3: Comparison A/B Prototype

**Pair 3: Comparison · TAC 459 Applied Natural Language Processing and Generative AI**

SceneSound helps filmmakers explore how different soundtracks change the feeling of the same scene. Upload a clip, describe the intended sound, and compare two audio directions against the same footage. Adjust the mix, choose a version, and download the audio or a video preview.

This is a student-developed application using Stability AI’s Stable Audio API.

- **Prototype entry point:** repository-root `app.py` on the comparison branch.
- **Shared MVP:** switch to the `main` branch and run its repository-root `app.py`. The root app on the comparison branch launches this prototype.
- **Source branch:** [prototype-3-selina-and-jamie](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie)
- **Live demo link:** [Open the comparison prototype](https://scenesound-prototype3.streamlit.app/)
- **No-credit demo:** choose **Try the demo (no credits needed)** inside the app to compare saved results without generating new audio.

## Purpose

Student filmmakers, independent creators, and editors need to hear a soundtrack in context before deciding whether it supports their story. This prototype explores one question:

> Does comparing two sound directions against the same footage help creators choose a soundtrack that fits their intended mood?

The prototype supports creative exploration and previewing. Editors still make the final decisions about timing, synchronization, and mixing.

## Features

| Feature | What users can do |
| --- | --- |
| Saved demo | Compare a 10-second scene with two saved soundtracks without an API request. |
| Scene setup | Upload footage, describe the sound, choose a mood and audio category, and set a preview length. |
| Two alternatives | Choose sound directions for A and B, upload saved audio, or generate new tracks. |
| Editable prompts | Review and edit locally constructed prompts before generation. |
| Explicit generation | Generate each version separately; playback and mix changes reuse existing audio. |
| A/B comparison | Switch soundtracks while reviewing the same moment in the scene. |
| Sound mix | Adjust soundtrack volume and ending fade; retain original clip audio when a track is present. |
| Selection and downloads | Choose A, B, or **Neither fits yet**; download the selected audio or MP4 preview. |

## User flow

### Try the saved demo

1. Select **Try the demo (no credits needed)**.
2. Allow the app to prepare both video previews.
3. Use **Play with A** and **Play with B** to compare the same scene.
4. Open **Sound mix** to adjust the soundtrack volume or ending fade.
5. Choose A, B, or **Neither fits yet**.
6. Download the selected soundtrack or the video with that soundtrack.

The demo uses existing recordings. Editing a description or changing a style does not transform saved audio. Loading the demo replaces saved uploads while retaining generated tracks and pending generation requests in the current session.

### Create a comparison for your own scene

1. Select **Create your own** and upload a video.
2. Describe the scene and desired sound, including exclusions such as “no vocals.”
3. Choose a mood, audio category, and preview length.
4. Choose **Upload saved audio** or **Create new soundtracks**.
5. For new audio, choose directions for A and B. Optionally open **Advanced: edit prompt** to review or revise the text.
6. Generate the versions you want to compare. Each **Generate** click submits a separate API request and uses provider credits.
7. Once previews are ready, compare, adjust the mix, select, and download.

If neither version fits, revise the sound direction or prompt and create another version, or upload different audio. Choosing **Neither fits yet** does not generate a replacement automatically.

**How previews work:** the written description guides audio generation; the video is used for previewing and is not automatically analyzed. Both versions use the same first portion of the clip. The soundtrack replaces original clip audio by default. Mix settings affect video previews and exports; audio-only downloads contain the unedited soundtrack.

## Interface screenshots

These are actual desktop screenshots of the working prototype. They show the interface and a nighttime city-intersection example; they are not mockups.

### Figure 1. Welcome screen and demo entry

The landing page introduces the comparison workflow and offers a saved demo or a custom scene.

![SceneSound welcome screen with branding, workflow stages, and demo and custom-scene buttons](screenshots/01-overview.webp)

### Figure 2. Scene setup

An uploaded clip, written sound brief, mood, audio category, and preview-length control establish the shared context for both versions. In this example, both previews use the first 10 seconds of a longer clip.

![Scene setup with an uploaded nighttime clip, a written description, Calm mood, instrumental music, and a 10-second preview](screenshots/02-scene-setup.webp)

### Figure 3. Mood selection

The mood menu lets users specify the intended emotional direction, including Calm, Tense, Hopeful, Mysterious, Melancholic, Joyful, and Urgent.

![Open mood menu showing the available emotional directions](screenshots/03-mood-options.webp)

### Figure 4. Audio category and source

Users can request instrumental music, ambience, or a sound effect, then choose between uploading saved audio and creating new soundtracks.

![Audio category menu and controls for uploading saved audio or generating new soundtracks](screenshots/04-audio-options.webp)

### Figure 5. Sound mixing and A/B playback

The comparison area combines a shared video player with soundtrack-volume and ending-fade controls. Original audio is unavailable in this example because the uploaded clip has no audio track.

![Sound mix controls above a nighttime video preview with Play with A and Play with B buttons](screenshots/05-comparison-and-mix.webp)

### Figure 6. Selection and downloads

After comparing, users select a version and receive a confirmation. Separate buttons download the video with the selected soundtrack or the original audio alone. This screenshot shows saved demo Version A selected.

![Version A selected, confirmation message, and separate video and audio download buttons](screenshots/06-selection-and-downloads.webp)

## Architecture and technical approach

The app runs as a Python/Streamlit web interface. Local code constructs editable text prompts, the Stable Audio integration generates audio, and FFmpeg assembles video previews. A small JavaScript player supports A/B switching.

```mermaid
flowchart TD
    UI["Streamlit interface"] --> WF["Prompt and generation workflow"]
    WF --> API["Shared Stable Audio integration"]
    API --> STATE["Session audio and job state"]
    UI --> SAVED["Uploaded or demo audio"]
    SAVED --> STATE
    STATE --> MIX["FFmpeg preview assembly"]
    UI --> MIX
    MIX --> PLAYER["A/B player and downloads"]
```

### AI and NLP

- **Local prompt construction:** `mvp_elements.prompts.build_prompt` combines the scene description, mood, audio category, duration, and selected sound direction. Users can review the resulting prompt before submission.
- **Pretrained audio generation:** `mvp_elements.audio` submits the prompt and duration to Stable Audio and retrieves the result using a generation ID. The prototype does not train or fine-tune an audio model and does not call Gemini.
- **Connection to the shared MVP:** the MVP demonstrates TF-IDF and cosine-similarity reference retrieval. This comparison interface focuses on auditioning alternatives and does not run that retrieval step.

### State and technical decisions

- Streamlit provides the interface without a separate native mobile codebase.
- `st.session_state` retains prompts, uploaded/generated audio, pending generation IDs, previews, and the selected version across ordinary page interactions. It is not permanent storage.
- Saved uploads and generated tracks are stored separately. Manually edited prompts are preserved until explicitly rebuilt.
- Generation is triggered by a **Generate** button. Playing, downloading, switching versions, and adjusting the mix do not submit a new generation request.
- Status checks retrieve an existing job. If checking pauses, users can check the same job again without submitting another generation. Forgetting a job only removes local tracking; it does not cancel provider processing.
- FFprobe reads clip duration and detects an original audio track. FFmpeg trims and assembles H.264/AAC MP4 previews using the selected mix settings.
- Preview reuse depends on the media and mix settings. Changing those settings requires a matching preview to be prepared again.
- The A/B player starts paused and is designed to preserve the playback position when switching versions.
- The prototype reuses SceneSound branding, with bundled assets supporting branches that lack the root shared assets.

### Main files

All paths below are relative to the repository root on the `prototype-3-selina-and-jamie` branch. Keep this README at that root so its `screenshots/` links resolve correctly.

| File or folder | Responsibility |
| --- | --- |
| `app.py` | Prototype entry point: interface, status display, preview coordination, selection, and downloads. |
| `prototype3_comparison/workflow.py` | Presets, prompt construction, generation actions, session state, and demo loading. |
| `preview.py` | Media metadata, duration checks, mixing, fades, and MP4 assembly; the root app imports this module as `preview`. |
| `prototype3_comparison/player.py` | Embeds the comparison player. |
| `prototype3_comparison/assets/comparison-player.js` | A/B player JavaScript; retain the player’s bundled asset layout. |
| `prototype3_comparison/branding.py`, `prototype3_comparison/comparison.css` | Branding and control styling; retain the branding module’s bundled layout. |
| `mvp_elements/prompts.py` | Shared local prompt builder imported by the workflow. |
| `mvp_elements/audio.py` | Shared Stable Audio integration imported by the workflow. |
| `examples/` | Demo files loaded beside root `app.py`: `demo_video.mp4`, `demo_audio_A.m4a`, and `demo_audio_B.m4a`. |
| `screenshots/` | The six interface captures embedded above, beside this README. |
| `requirements.txt` | Python dependencies for this branch. |
| `packages.txt` | System dependency declaration for hosted deployment, including `ffmpeg`. |

The supplied code confirms the imports and demo lookup paths above. The player and branding source files were not included in this path review; preserve their existing asset locations. Image links in this README remain relative to the README, not to the Python modules.

This prototype depends on `mvp_elements/`. Do not remove that folder when packaging the comparison branch. Python filenames in the repository should use their module names (`app.py`, `preview.py`), without attachment-download suffixes such as `(9)` or `(1)`.

## Setup and local launch

Use Python 3.11 or 3.12. Install the repository’s Python dependencies and ensure **FFmpeg and FFprobe** are available on your system PATH.

From the SceneSound repository root on macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, create the environment with `python -m venv .venv`, activate it with `.venv\Scripts\Activate.ps1`, then run the same installation command.

On macOS with Homebrew, install the media tools if needed:

```bash
brew install ffmpeg
```

Verify the tools and launch the prototype:

```bash
ffmpeg -version
ffprobe -version
python -m streamlit run app.py
```

For later sessions, activate the existing environment and run the launch command from the repository root. On the comparison branch, root `app.py` launches this prototype. On `main`, root `app.py` launches the shared MVP. Streamlit deployment should select the comparison branch and `app.py` as its main file path.

### API key for new generation

The saved demo and uploaded-audio comparison do not require an API key. To generate new audio, create `.streamlit/secrets.toml` in the **repository root** and add your own key:

```toml
STABILITY_API_KEY = "PASTE_YOUR_OWN_KEY_HERE"
```

Restart Streamlit after adding the key. Generation also requires available provider credits. Keep `secrets.toml` excluded from Git and submitted ZIPs; share setup instructions and placeholders, never real credentials. Hosted deployments require secrets to be configured on the hosting platform.

## Sharing a clickable demo

For temporary access to a local instance, keep Streamlit running and open a second terminal:

```bash
cloudflared tunnel --url http://localhost:8501
```

Cloudflare prints a public HTTPS link. Share that actual link and keep both processes running, with the computer awake and connected. A new tunnel may receive a different address. `localhost` is accessible only on the host computer; a private network address is not a general public link.

A public instance with a working API key can allow visitors to spend its credits. For a no-spend demonstration, run without a live generation key and use the saved demo or uploaded audio. For availability after the local computer is off, deploy to a host that supports Python, FFmpeg, and FFprobe.

## Known limitations

- **Text-guided generation:** the app does not analyze video content, automatically synchronize sound cues, or rank audio quality.
- **Short previews:** previews use the beginning of the clip, with a duration of 1–30 whole seconds that cannot exceed the clip length. There is no timeline editor or start-offset selection.
- **Style comparison:** both generated versions use Stable Audio. This is not a comparison between different model providers. Both versions currently share the selected saved/generated audio-source mode.
- **Basic mixing:** mix settings apply equally to both versions. There is no perceptual loudness matching or professional dialogue/music balancing. Audio-only downloads exclude preview volume, fades, and original clip audio.
- **Temporary state:** projects, prompts, media, and pending job IDs are session-based. Download outputs before the session ends or the server restarts. There are no accounts or permanent project storage.
- **External dependencies:** new generation needs a valid key, provider access, and credits. Status checking may pause; forgetting a job does not cancel it or guarantee a refund.
- **Rendering and playback:** preview preparation uses server resources. Codec support and browser playback behavior may vary. A disabled version button means its usable preview is not ready in the current mode.
- **Formats:** the interface accepts MP4, MOV, and M4V video and MP3, WAV, M4A, AAC, and OGG audio; actual compatibility depends on the codecs and installed tools.
- **Prototype deployment:** there is no production worker queue, per-user generation budget, or production concurrency management.
- **Demo provenance:** saved audio was extracted from the team’s supplied preview files. Original generation prompts and styles are not verified. Retain the demo media’s provenance notes and any required attribution alongside the files in `examples/`.

## References

- [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)
- [Streamlit fragments](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)
- [Streamlit iframe](https://docs.streamlit.io/develop/api-reference/text/st.iframe)
- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)
- [Stable Audio API reference](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

Keep media attribution and provenance alongside the demo assets in repository-root `examples/`. A separate `examples/README.md` was not supplied in this path review.
