# Architectural & Technical Decisions

Chronological record of why SceneSound chose X over Y, with dates and trade-offs.

## 2026-11-30 — Select Prototype 3 UI as the Final Studio Foundation *(Prompting & Studio Team)*
- **Decision:** Build `app.py` on Prototype 3's three-step layout and video comparison flow while integrating Prototype 1's mood/prompt analysis and Prototype 2's conversational revision/history.
- **Why:** Prototype 3 provided the clearest creator workflow and closest match to the shared MVP, while Prototypes 1 and 2 contributed stronger prompting and revision modules (`mvp/`).
- **Trade-off:** Editor timeline work stays in browser/session state until **Create version** renders a WAV snapshot.

## 2026-12-04 — Local Deterministic NLP Instead of an External LLM for Prompting & Revisions *(Prompting & NLP)*
- **Decision:** Implement mood suggestion (`mvp/mood.py`), reference retrieval (`mvp/nlp.py`), and feedback revision parsing (`mvp/refinement.py`) using scikit-learn TF-IDF and Python rules rather than calling Gemini/OpenAI.
- **Why:** Keeps prompt drafting instant, deterministic, zero-cost, and testable offline without adding another API key or latency step before Stable Audio generation.
- **Trade-off:** Lexical matching and regex rules can miss synonyms or complex multi-clause exclusions, so users always review and edit the composed prompt before generating.

## 2026-12-08 — Firebase Auth + Firestore + Cloud Storage Over Postgres + S3 *(Auth & Persistence)*
- **Decision:** Persist accounts, roles, project metadata, job state, and media via Firebase Admin SDK (`firebase_backend.py`, `cloud_storage.py`) with deny-all client rules (`firestore.rules`, `storage.rules`) instead of separate Postgres + S3 services.
- **Why:** Combines managed Email/Password authentication, email verification, password reset, Firestore persistence, and private object storage without maintaining SQL migrations or custom password-hashing code.
- **Trade-off:** The backend serves project downloads and validates uploads. Direct upload mode moves the initial transfer to a private staging object. Composite queries require explicit indexes (`firestore.indexes.json`).

## 2026-12-11 — Render + Nginx + FastAPI Gateway for `HttpOnly` Cookie Auth *(Auth & Deployment)*
- **Decision:** Host behind Nginx + FastAPI (`Dockerfile`, `nginx.conf.template`, `auth_gateway.py`, `start.sh`) instead of relying solely on Streamlit Community Cloud's `window.sessionStorage` bridge.
- **Why:** Streamlit cannot set `HttpOnly; Secure` cookies directly; a same-origin gateway enables server-verified `HttpOnly` Firebase session cookies, login rate limiting, and immediate logout revocation.
- **Trade-off:** Hard browser reloads reset Streamlit's in-memory `st.session_state`, so active project selection is persisted per tab via `?project=<id>` (`browser_session.py`, `firebase_ui.py`) and re-verified on the server.

## 2026-12-12 — Dedicated FastAPI FFmpeg Worker (`scenesound-worker`) for Video Previews *(Media & Infrastructure)*
- **Decision:** Offload FFmpeg audio/video rendering (`worker_service.py`, `Dockerfile.worker`, `mvp/preview_cache.py`) to a second Render service coordinated via Firestore `preview_cache` leases and `X-Worker-Secret`.
- **Why:** Prevents heavy FFmpeg CPU/memory usage from blocking or crashing the main Streamlit web service.
- Configure the worker URL and shared secret on the web service, and matching credentials on the worker. FFmpeg runs in the worker process. The web caller waits up to 190 seconds after acceptance. A caller timeout leaves the six-minute Firestore lease intact so a live worker can finish. After a restart, the same settings can reclaim an expired lease. Monitor worker health and application errors separately. Revisit a durable queue if interruption frequency or overlapping renders justify one.
- **Handoff for auth & acceptance verification.** Keep the same project, footage, soundtrack and mix settings when offering a preview retry. Use the cache record's media ID to identify a finished export. On staging, interrupt a disposable render and verify that the retried MP4 plays with audio, uses one saved output, and causes zero Stable Audio submissions. [Local recovery evidence and staging checks](RELEASE_VERIFICATION.md)

## 2026-12-12 — Generation recovery and spending controls *(Generation & Operations)*

Reserve a single active generation per project and one allowance unit per verified user in a Firestore transaction before contacting Stable Audio. Store the provider ID so another session can poll the same attempt. A definite submission rejection releases the allowance. An uncertain submission keeps its reservation because the provider may have accepted it. A five-minute check lease prevents concurrent downloads and lets another session resume an abandoned check.

Use Stable Audio’s existing asynchronous jobs for generation. The app needs no additional audio-generation worker for this flow. The configured limit is four per user per UTC day across projects. The shared demo account shares that allowance. For aggregate spending, record the provider balance and agreed budget before a paid test. The dashboard estimates credits on first audio receipt. Set the web limit to zero to pause new submissions while permitting status checks and playback.

## Additional Team Decisions
- **Editor architecture (`editing_workspace/`) — *(Soundtrack Editor · December 2026)*:** Embedded a custom HTML/CSS/JavaScript Web Audio component (`editing_workspace/frontend/audio.js`, `workspace.js`) inside Streamlit instead of Python-only widgets so playhead scrubbing, trimming, fade envelopes, mute/solo mixing, and A/B snapshot playback respond smoothly in-browser without triggering full-page Streamlit reruns on every adjustment. Trade-offs: unrendered timeline edits stay in browser/session state until **Create version** saves a WAV, and `editing_workspace/frontend/tokens.css` must be kept synchronized with `static/tokens.css` via `tools/sync_editor_tokens.py`.
- **Private uploads and comparison (December 12, 2026).** A five-minute signed PUT binds a random staging key, exact size, MIME type and create-only precondition. A browser cannot supply a final path or get read access from the grant. A revoked user may still PUT until expiry, but cannot finalize. Validating and saving through the existing backend costs an extra read and write while preserving project isolation and deduplication. The proxied mode remains available for local setups. Comparing two to four versions bounds the number of MP4s held in memory. Each uses the same footage and duration, and switching preserves playback position. Audio downloads retain the selected source. Video downloads contain the rendered mix.
