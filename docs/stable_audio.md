# Stable Audio integration — current final app

## Architecture

The reviewed prompt reaches `generation_ui.generation_controls`, which delegates to `mvp.generation_jobs`. The job module checks the current user/project, validates the request, reserves quota with a write precondition and then calls the provider adapter in `mvp/audio.py`. The current request selects `stable-audio-3`, with MP3 output.

No Gemini key or separate language-model API is required by this runtime. Local course NLP constructs/revises prompts; Stable Audio supplies pretrained audio generation. No audio-model training or fine-tuning is implemented.

| Layer | Responsibility |
| --- | --- |
| `mvp/prompts.py` | Build/validate editable audio instructions from the written brief and optional references. |
| `studio_pages/revisions.py`, `mvp/refinement.py`, `mvp/iteration.py` | Interpret a plain-language change request using local rules; retain parent and preference metadata, then return to prompt editing. |
| `generation_ui.py` | Explicit submit/check/reopen/forget controls and allowance display. |
| `mvp/generation_jobs.py` | Durable current-job/attempt state, compare-and-set updates, app quota reservation and private completed-result save. |
| `mvp/audio.py` | HTTP submission and result retrieval; input/status handling without automatic paid-request retries. |
| `cloud_storage.py`, `project_state.py` | Private media, version metadata and saved scene/history/preferences. |

## Setup and user flow

Use [release setup](RELEASE_SETUP.md), including configured Firebase and a server-side `STABILITY_API_KEY`. A key alone does not configure accounts, private projects or Storage. Real provider requests need available provider credits and enabled submissions.

1. Sign in and create/open an owned project on Home. Create the prompt on Step 1 and review/edit it on Step 2.
2. On Generate audio, choose the explicit Generate action. The request includes the submitted prompt, duration, mood/signature and optional revision parent/feedback.
3. While pending, check the existing request rather than resubmitting. The preceding completed audio remains available.
4. On completion, the result is privately saved and can be played/downloaded or reopened from its project.
5. To iterate, describe what should stay or change. Review the revised prompt before explicitly generating another version.

Current job statuses include submitting, pending, uncertain, ready, failed and dismissed. Job state and provider IDs are stored in Firestore, not only browser session state. The browser still keeps temporary playback bytes and unsaved editor state.

## Adapter contract

- `start_audio_generation(prompt, duration, api_key)` submits one request and returns its provider ID.
- `fetch_audio_result(generation_id, api_key, ...)` checks an existing result, returning None while pending or audio bytes on completion.
- `wait_for_audio(...)` is an optional polling helper; the app uses explicit status controls.
- `StableAudioError` carries provider/network failures for handling at the UI boundary. Validate before submitting and do not expose credentials.

The app should use generation_jobs rather than calling the adapter directly from multiple UI paths; bypassing it could omit quota, concurrency or ownership controls.

## Usage and recovery

Daily generation is unlimited by default. Omit the limit or set it to `"unlimited"` to allow repeated takes. The environment variable `SCENESOUND_DAILY_GENERATION_LIMIT` overrides top-level Streamlit Secrets. Zero blocks new submissions, not retrieval. One active request is allowed per project. These are app counters, not a billing statement.

Confirmed rejection can release the app reservation. Accepted/ambiguous requests continue to count. Unknown acceptance is not automatically retried, because the provider may already be working. An authorized recovery action stops app tracking; it does not cancel provider processing or guarantee a refund. Preserve the provider ID whenever one is known.

Playing/downloading existing audio, drafting text, comparing versions and building an MP4 do not submit a fresh audio generation. Provider result retention/pricing/limits are external terms; check current official documentation before relying on them.

## Verification

See [release verification](RELEASE_VERIFICATION.md) for executed offline tests and the distinction from SDK/emulator/browser tests. Historical MVP media/screenshots provide examples, not a current live API acceptance result. Record any authorized live generation in [acceptance results](ACCEPTANCE_RESULTS.md), without private keys or tokens.

References: [Stability API documentation](https://docs.stability.ai/api-reference/stable-audio/text-to-audio), [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state).
