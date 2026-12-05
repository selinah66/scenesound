# SceneSound — Soundtrack Comparison Prototype

**Pair 3: Comparison · TAC 459 Applied Natural Language Processing and Generative AI**

SceneSound helps filmmakers hear how different soundtracks change the feeling of
the same movie scene. This prototype lets users create or upload two audio
alternatives, preview them against one short clip, adjust the mix, and download
the version that best supports their story.

SceneSound is a student-developed application using Stability AI's Stable Audio API.

- **Entry point:** `prototypes/comparison/app.py`
- **Shared MVP:** root `app.py` as main implementation.
- **Source branch:** [prototype-3-selina-and-jamie](https://github.com/selinah66/scenesound/tree/prototype-3-selina-and-jamie)
- **Public demo:** add the current public HTTPS URL here after starting a tunnel or deploying the app. A localhost address is not a public demo link.

## 1. Purpose and intended users

The prototype targets student filmmakers, independent creators, and editors
exploring audio for short scenes. Their decision is often emotional and
contextual: a soundtrack that sounds good alone may not fit the footage.

The comparison experiment asks:

> Can hearing two sound directions against the same scene help creators choose a soundtrack that better matches their intended mood and story?

This prototype focuses on auditioning alternatives. Editors remain responsible
for final timing, creative selection, and professional mixing.

## 2. What the prototype does

| Feature | Behavior |
| --- | --- |
| Saved demo | Loads one 10-second clip and two prerecorded audio examples without a generation request. |
| Scene setup | Accepts a video, written description, intended mood, audio category, and preview duration. |
| Two sound directions | Provides music, ambience, and effect presets, plus a custom direction. |
| Editable prompts | Builds prompts locally, with advanced editing optional. Manual edits survive setting changes. |
| Audio generation | An explicit Generate A/B click submits one Stable Audio request for that version. |
| Automatic preparation | Checks existing generation jobs and assembles completed audio/video previews. |
| A/B playback | Shows one video player with Play with A / Play with B controls that switch at the same scene position. |
| Sound mix | Adjusts soundtrack volume and ending fade. An option is to retain and adjust the original scene audio. |
| Selection and export | Offers A, B, or Neither. Downloads the selected MP4 and original audio separately. |
| Optional feedback | Keeps reasons and notes in the current session, with no database or CSV export. |

## 3. User flow

### A. Try the saved demo

1. Click **Try the demo — no credits needed**.
2. Wait while both video previews are prepared automatically.
3. Press **Play with A**, seek to a moment in the scene, and press **Play with B**.
4. Optionally open **Sound mix** to adjust volume or the ending fade.
5. Choose the soundtrack that works better, or select **Neither fits yet**.
6. Download the chosen video or original audio. Feedback is optional afterward.

The example audio is prerecorded. Changing the description or a style selector
does not transform those saved recordings. Loading the demo replaces saved
uploads while retaining completed generated tracks and pending generation jobs.

### B. Create audio for your own scene

1. Click **Create your own** and upload a supported video.
2. Describe the setting, action, sounds, and any exclusions. Choose the mood,
   audio category, and preview duration.
3. Choose **Create new soundtracks** or **Upload saved audio**.
4. For generation, choose a direction for A and B. Optionally expand
   **Advanced: edit prompt** to revise the full text.
5. Click **Generate A** and/or **Generate B** deliberately. Each click submits
   a separate generation and may use provider credits.
6. Wait for status checks and previews to complete automatically, then compare.
7. Choose, mix, and download. One available version can also be downloaded while
   the other is unavailable.

**Important expectations:** Audio follows the written description. The app does
not automatically understand the video. Both previews use the same first N
seconds. Original clip audio is replaced by default, or retained when enabled in
Sound mix. Audio-only downloads contain the original soundtrack, with volume, fades,
and source-audio mixing applied to the video exports.

## 4. UI screenshots and design artifacts

**Actual interface screenshots have not been supplied with this README. Add
these captures before submitting the design documentation.** Do not label a
proposed mockup or a movie frame as a screenshot of the working interface.

Create `prototypes/comparison/screenshots/` and use these filenames:

| File | What to capture | What it demonstrates |
| --- | --- | --- |
| `01-start.png` | SceneSound header, demo/create entry actions, and scene setup. | Purpose, branding, and entry into the workflow. |
| `02-directions.png` | A/B direction cards and one expanded advanced prompt. | Different audio choices and editable prompt control. |
| `03-comparison.png` | The prepared A/B player and expanded Sound mix controls. | Same-scene comparison, volume, fade, and source-audio options. |
| `04-selection.png` | A selected soundtrack, confirmation, and video/audio download buttons. | The completed user journey and usable exports. |
| `05-mobile.png` | The working page at phone width, or a real phone screenshot. | Mobile layout and accessible controls. |

On macOS, use **Shift + Command + 4** to capture the relevant part of the browser.
The saved demo is sufficient for screenshots; another paid generation is not
necessary. Avoid showing secrets, personal uploads, or unrelated browser tabs.

After saving the actual images, embed them below this paragraph using relative
links. For example:

```markdown
![Start screen and scene setup](screenshots/01-start.png)
![Two sound directions and advanced prompt](screenshots/02-directions.png)
![A/B comparison and sound mixing](screenshots/03-comparison.png)
![Selected soundtrack and downloads](screenshots/04-selection.png)
![Mobile interface](screenshots/05-mobile.png)
```

If separate mockups are required, add them under `design/` with captions stating
what is proposed versus implemented. The current layout organizes the interface
into three stages: **Set the scene → Shape alternatives → Compare and choose**.

## 5. Architecture and technical approach

```mermaid
flowchart TD
    UI["Streamlit interface: app.py"] --> WF["workflow.py: prompts and job state"]
    WF --> MP["Shared mvp.prompts: local prompt construction"]
    WF --> API["Shared mvp.audio: Stable Audio API"]
    API --> MEDIA["Completed audio held in session state"]
    UI --> SAVED["Uploaded or bundled saved audio"]
    SAVED --> MEDIA
    MEDIA --> FF["preview.py: FFmpeg and FFprobe"]
    UI --> FF
    FF --> PLAYER["player.py and JavaScript: A/B playback"]
    PLAYER --> OUT["Selection and media downloads"]
```

### AI and NLP

- `mvp.prompts.build_prompt` combines the written scene, mood, category,
  duration, and sound direction into an editable prompt.
- `mvp.audio` submits the reviewed text and separate duration parameter to
  Stable Audio and retrieves the completed audio using its generation ID.
- The prototype uses pretrained API inference. It does not train or fine-tune
  an audio model and does not call Gemini.
- The shared MVP demonstrates TF-IDF/cosine-similarity reference retrieval.
  This comparison interface does not run that retrieval.

### State, processing, and design decisions

- Python and Streamlit provide one web application without a separate mobile
  codebase. The layout adapts to smaller screens.
- `st.session_state` holds prompts, saved/generated audio, generation IDs,
  previews, choices, and notes. Saved uploads and generated tracks are separate.
- Initial, untouched drafts follow setting changes. Manually edited prompts are
  preserved until the user explicitly rebuilds them.
- Generate buttons are the only submission path. Ordinary reruns, playback,
  downloads, demo loading, and mix changes do not submit generation requests.
- A Streamlit fragment checks pending jobs about every three seconds while the
  session is active. Checks pause after an error or two minutes. Users can check
  the same job again under Generation help without resubmitting it.
- FFprobe reads video duration and whether an original audio track exists.
  FFmpeg creates H.264/AAC MP4 previews with consistent duration and mix settings.
- Preview caching uses the video, audio, duration, volume, fade, and original-audio
  settings. Changed inputs invalidate the matching preview. Failed exports
  require an explicit retry; interrupted builds without a result/error resume.
- The player starts paused. Its A/B labels use saved generation metadata rather
  than newly changed style selectors. Unknown demo metadata stays unspecified.
- The main app's branding is reused. Root shared assets are preferred, with
  bundled copies supporting branches that do not yet have them.

### Main files

| Path | Responsibility |
| --- | --- |
| `app.py` | User interface, automatic status section, preview orchestration, selection, and downloads. |
| `workflow.py` | Presets, prompt protection, state migration, explicit API actions, and demo loading. |
| `preview.py` | Video metadata, duration checks, local mixing, fades, and MP4 assembly. |
| `player.py` | Builds and embeds the A/B video player. |
| `assets/comparison-player.js` | Playback-position preservation and soundtrack switching. |
| `branding.py`, `comparison.css` | Shared identity, sections, cards, buttons, and responsive styling. |
| `examples/` | Saved demo clip, two M4A tracks, and provenance notes. |
| `screenshots/` | Actual UI captures to add for the design submission. |

Paths in this table are relative to `prototypes/comparison/`.

## 6. Setup and local launch

Use Python 3.11 or 3.12 and Streamlit 1.40 or later. Follow the root repository's
requirements file; no additional Python packages were added for this prototype.
FFmpeg and FFprobe must be available on PATH.

From the SceneSound repository root, create an environment if needed:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On macOS, install the media tools if missing:

```bash
brew install ffmpeg
```

Check and launch:

```bash
ffmpeg -version
ffprobe -version
python -m streamlit run prototypes/comparison/app.py
```

For later sessions, activate `.venv` and launch; do not recreate the environment.

## 7. Create a clickable public demo URL

A quick tunnel provides temporary access to the local app. It is not permanent
hosting, and `localhost` or a private `192.168...` address will not give remote
reviewers general access.

**Terminal 1 — keep Streamlit running:**

```bash
python -m streamlit run prototypes/comparison/app.py
```

**Terminal 2 — start Cloudflare Tunnel:**

```bash
cloudflared tunnel --url http://localhost:8501
```

Copy the **actual `https://...trycloudflare.com` URL** printed in Terminal 2.
Open it in a private browser window or on a phone using cellular data to verify
external access. Share that HTTPS URL and add it to the Public demo line above.
Do not reuse an old tunnel hostname or paste the example placeholder as a link.
To make the README link clickable, replace the placeholder in this Markdown:

```markdown
[Open the SceneSound demo](PASTE_THE_ACTUAL_HTTPS_URL_HERE)
```

Keep both terminals open and the computer awake and connected. Stopping either
process ends access; a new quick tunnel normally has a new hostname. If the app
uses another port, use that same port in the tunnel command.

**Generation access:** visitors share the server's configured integration. A
public link can therefore allow others to spend credits if your server has a
working API key. Asking visitors to choose the demo is not an enforced limit.
For a no-spend public demonstration, use an app instance configured without a
live generation key; the prerecorded demo and saved uploads still work.

For an assessed link that must remain available after the computer is off,
deploy the entry point to a Python host with FFmpeg/FFprobe support and configure
secrets on the server. A temporary tunnel alone does not provide that availability.

## 8. Known limitations

- Preview duration is limited to 1–30 whole seconds and cannot exceed the clip.
  Shorter-than-one-second clips are rejected. Previews use the clip's beginning;
  there is no timeline editor or automatic placement of sound cues.
- Video formats offered are MP4, MOV, and M4V. Saved audio accepts MP3, WAV, M4A,
  AAC, and OGG; actual codec compatibility depends on FFmpeg and the browser.
- Generation follows text, not visual understanding. Results can require prompt
  revision and another paid generation. There is no automatic quality ranking.
- Both alternatives currently use the same audio-source mode. This is not a
  multi-provider model-comparison interface.
- Volume controls apply the same gains to both versions; they do not perform
  perceptual loudness matching or professional dialogue/music balancing.
- Audio-only downloads are unprocessed originals. Mix settings are reflected in
  MP4 exports, not in a separate processed audio-only file.
- Prompts, audio, pending IDs, selection, and notes are session-based. There are
  no accounts, permanent project storage, central feedback collection, or CSVs.
  Download work before closing the session or restarting the server.
- Status checking can pause; forgetting a job does not cancel provider processing
  or guarantee a refund. Generation requires a valid key and available credits.
- Local rendering takes time and resources. This prototype does not include a
  worker queue, production concurrency controls, or a per-user generation budget.
- A disabled B button means that its usable preview is not available in the
  current source mode. Read the displayed reason or try the bundled demo.
- Browser playback and iframe policies can differ. Verify A/B switching in the
  target browser; downloaded MP4s provide a local playback alternative.
- The saved examples are extracted from the team's supplied preview files;
  original generation prompts/styles are unknown. See `examples/README.md` for
  provenance and retain any required original-footage attribution.

## 9. Verification and submission checklist

Completed implementation checks used no live generation requests: Python and
JavaScript syntax, offline interaction simulation, player switching logic, and
actual FFmpeg exports. Checks covered selection/download matching, prompt edit
preservation, job retention, paused checks/recovery, interrupted-preview recovery,
volume/fade behavior, original-audio mixing, and invalid media/settings.

- [ ] Launch from a clean environment using the documented command.
- [ ] Try the demo without a key; confirm A and B both become playable.
- [ ] Seek within A and switch to B; check the scene position.
- [ ] Change volume/fade and test retaining original audio on a clip that has it.
- [ ] Choose A/B/Neither; open downloaded MP4 and audio files.
- [ ] Confirm prompt edits survive setting changes.
- [ ] Add actual screenshots and any required, clearly labeled mockups.
- [ ] Test the public HTTPS link from outside the host's Wi-Fi.
- [ ] Exclude real secrets and include run instructions in the submitted codebase.

## References

- [Streamlit fragments](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)
- [Streamlit iframe](https://docs.streamlit.io/develop/api-reference/text/st.iframe)
- [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)
- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)
- [Stable Audio API reference](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
