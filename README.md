# SceneSound — Prototype 3: Comparison A/B Prototype

This prototype compares two styles from the same Stable Audio model using one
shared scene, mood, audio type, duration, and uploaded video. It is isolated
from the shared MVP under `prototypes/comparison/` and reuses
`mvp.audio.start_audio_generation`, `mvp.audio.fetch_audio_result`, and
`mvp.prompts.build_prompt`.

## What it adds

- One short video upload and shared scene, mood, audio type, and duration.
- Separate Style A and Style B selectors and editable prompts.
- A no-credit mode that accepts two saved soundtrack files for interface demos.
- Independent Stable Audio generation IDs, status, errors, submitted prompts,
  and audio bytes for A and B. A failure does not discard the other version.
- FFmpeg MP4 previews with the original video's audio excluded. Both previews
  use the same video segment and requested duration; short soundtrack files are
  padded and long ones are trimmed.
- Separate audio and MP4 downloads, plus an A / B / No preference selector and
  a download button for the selected preview.
- A changed video upload invalidates both combined previews. Existing audio is
  retained so the previews can be rebuilt for the new clip.

## Run it

From the repository root, install the Python requirements and run:

```bash
pip install -r requirements.txt
streamlit run prototypes/comparison/app.py
```

Install FFmpeg (including `ffprobe`) separately and ensure both executables are
on `PATH`. To generate audio, add the Stability API key to
`.streamlit/secrets.toml`:

```toml
STABILITY_API_KEY = "your-api-key"
```

Choose **Saved audio (no credits)** to demonstrate the interface without API
calls. Upload one MP3/WAV/M4A/AAC/OGG file per version, then build both previews.
For live generation, select **Generate with Stable Audio**, generate A and B
independently, and use each version's Check button until its audio is ready.
Build each preview after the corresponding audio is ready.

## Limitations

- This compares two prompt styles with the same Stable Audio model; it does not
  compare models or analyze the video contents.
- The source video's original audio is intentionally omitted in this first
  prototype. Each preview embeds its own soundtrack; the players are not
  synchronized and switching between them is manual.
- The uploaded video must be at least as long as the selected target duration.
  FFmpeg re-encodes previews as H.264/AAC MP4, so build time depends on clip
  length and machine speed.
- Generation is asynchronous. Each Check button checks only its own saved job;
  a pending generation ID remains available after a status request error.
- State is kept in the Streamlit session. Reloading the app can discard job IDs,
  uploaded media, and results.
- A and B are generated separately and may differ in ways beyond the chosen
  style because generative output is not deterministic.
