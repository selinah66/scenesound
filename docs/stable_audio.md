# SceneSound — Stable Audio Integration

Technical documentation for the shared MVP’s audio-generation component, implemented in repository-root `mvp/audio.py` and connected to the Streamlit interface in `app.py`.

## Purpose and current scope

The integration turns a reviewed text prompt into an audio result using Stable Audio. It supports request submission, generation-ID tracking, status checks, error handling, and retrieval of completed audio. The MVP then provides playback, downloads, and optional video-preview assembly.

The team’s local Python code handles reference retrieval and prompt construction. Stable Audio provides pretrained audio generation. This integration does not call Gemini or train an audio model.

## Setup

From the repository root, activate the project environment and install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create `.streamlit/secrets.toml` in the repository root:

```toml
STABILITY_API_KEY = "PASTE_YOUR_OWN_KEY_HERE"
```

Use your own Stability API key and available credits. Restart Streamlit after configuring the key. Keep this file excluded from Git and submission archives. On Streamlit Community Cloud, configure the same setting in the app’s Secrets settings; a GitHub Actions secret is not automatically available to the deployed Streamlit app.

Launch the shared MVP:

```bash
python -m streamlit run app.py
```

Retrieval, local prompt construction, and sample-audio playback work without a generation key. FFmpeg is required for video-preview assembly, not for submitting audio requests.

## Request lifecycle

| Stage | Application behavior |
| --- | --- |
| Prepare | Build an editable prompt from the scene, mood, audio category, duration, and user-selected references. |
| Submit | An explicit **Generate audio** action calls `start_audio_generation` once and receives a generation ID. |
| Retain | Save the ID and submitted settings in session state so later interactions refer to the same request. |
| Check | **Check generation status** calls `fetch_audio_result` with the saved ID. A pending result does not require another submission. |
| Complete | Store the returned audio bytes and display playback and download controls. |
| Preview | Combine the saved audio with uploaded footage locally. Previewing does not submit another audio generation. |

The previous completed result stays available while a new request is pending. Keep each result associated with its submitted prompt and duration so edits to the next request do not relabel older audio.

## Python interface

The integration’s documented interface is:

| Function or exception | Responsibility |
| --- | --- |
| `start_audio_generation(prompt, duration, api_key)` | Submit one request and return its generation ID. |
| `fetch_audio_result(job_id, api_key)` | Retrieve an existing request; return `None` while pending or audio bytes when ready. |
| `wait_for_audio(job_id, api_key, timeout_seconds=300, poll_seconds=10)` | Optional script helper that polls an existing job rather than submitting one. |
| `StableAudioError` | Report a provider/network failure through a message suitable for the interface. |
| `ValueError` | Report invalid local inputs before submission. |

Example integration outline, with `edited_prompt`, `duration`, and `api_key` supplied by the application:

```python
from mvp.audio import start_audio_generation, fetch_audio_result

# Run only after an explicit Generate action.
job_id = start_audio_generation(edited_prompt, duration, api_key)

# Save job_id immediately. Run this separately when checking status.
audio_bytes = fetch_audio_result(job_id, api_key)
if audio_bytes is None:
    print("Still processing; check this same request again later.")
else:
    print("Audio is ready for playback and download.")
```

In Streamlit, retain completed bytes in `st.session_state` and render `st.audio` and download controls outside the generation-button block. Use the format returned by the integration; the supplied MVP result is an MP3, displayed with `audio/mpeg`.

## Errors and recovery

| Situation | Handling |
| --- | --- |
| Missing key | Explain how to configure the secret; offer sample audio for exploration. |
| Invalid local input | Correct the prompt or settings before submitting. |
| Authentication or insufficient-credit error | Check the configured account and credits before making another request. |
| Pending generation | Keep the generation ID and check it again. |
| Status-check network failure or rate limit | Preserve the ID and retry the status check later. |
| Submission connection failure | Acceptance may be uncertain. Avoid automatically repeating a submission that could create another paid job. |
| Missing or expired result | Explain that the result may no longer be retrievable. Download completed work promptly. |
| Unrecoverable pending job | Use **Forget pending request** to clear local tracking if needed. This does not cancel provider processing or guarantee a refund. A new generation can incur another charge. |

A local polling timeout stops local waiting; it does not cancel the remote job. Keep the ID if it is available. Session state is temporary, so a server restart or lost session may also remove local tracking.

## Credit use and secrets

New generation requests can use provider credits. Playback, downloads, local retrieval, sample loading, and FFmpeg previews do not create new audio generations. Status checks retrieve the existing job rather than resubmitting it.

The key belongs on the server. Do not put it in source code, screenshots, example prompts, media metadata, or the public repository. Visitors to a hosted app with generation enabled may use its configured credits.

## Evidence and verification limits

- The team reports successful hosted-app and sample-audio playback tests.
- Supplied MVP screenshots show a submitted request and a completed 10-second result labeled as generated with Stable Audio.
- The team supplied `scenesound_generated.mp3` and `scenesound_prompt.txt` from the demonstration session. The audio file was checked as approximately 10 seconds, stereo, 44.1 kHz; the prompt requests a tense rainy-alley soundscape.
- The original integration notes report 14 passing offline tests with mocked HTTP responses. That is a historical result, not a claim that the current repository’s tests were rerun during this documentation update.
- This edit made no live API request and does not measure output quality or production reliability.

Where the test suite is included, run it from the repository root:

```bash
python -m unittest discover -s tests -v
```

Review provider documentation for current API requirements, limits, result availability, and pricing. This document describes the project integration rather than fixing those external terms in place.

## References

- [Stability AI platform](https://platform.stability.ai/)
- [Stable Audio text-to-audio reference](https://docs.stability.ai/api-reference/stable-audio/text-to-audio)
- [Audio result retrieval reference](https://docs.stability.ai/api-reference/audio-results/fetch-audio-result)
- [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)

The integration is SceneSound project code. The shared MVP README describes the class NLP components and the full user workflow.
