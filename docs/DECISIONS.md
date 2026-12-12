# Architectural & Technical Decisions

Chronological record of why SceneSound chose X over Y, with dates and trade-offs.

## 2026-11-30 — Select Prototype 3 UI as the Final Studio Foundation *(Member 1 / Team)*
- **Decision:** Build `app.py` on Prototype 3's three-step layout and video comparison flow while integrating Prototype 1's mood/prompt analysis and Prototype 2's conversational revision/history.
- **Why:** Prototype 3 provided the clearest creator workflow and closest match to the shared MVP, while Prototypes 1 and 2 contributed stronger prompting and revision modules (`mvp/`).
- **Trade-off:** Editor timeline work stays in browser/session state until **Create version** renders a WAV snapshot.

## 2026-12-04 — Local Deterministic NLP Instead of an External LLM for Prompting & Revisions *(Member 1)*
- **Decision:** Implement mood suggestion (`mvp/mood.py`), reference retrieval (`mvp/nlp.py`), and feedback revision parsing (`mvp/refinement.py`) using scikit-learn TF-IDF and Python rules rather than calling Gemini/OpenAI.
- **Why:** Keeps prompt drafting instant, deterministic, zero-cost, and testable offline without adding another API key or latency step before Stable Audio generation.
- **Trade-off:** Lexical matching and regex rules can miss synonyms or complex multi-clause exclusions, so users always review and edit the composed prompt before generating.

## 2026-12-08 — Firebase Auth + Firestore + Cloud Storage Over Postgres + S3 *(Member 4)*
- **Decision:** Persist accounts, roles, project metadata, job state, and media via Firebase Admin SDK (`firebase_backend.py`, `cloud_storage.py`) with deny-all client rules (`firestore.rules`, `storage.rules`) instead of separate Postgres + S3 services.
- **Why:** Combines managed Email/Password authentication, email verification, password reset, Firestore persistence, and private object storage without maintaining SQL migrations or custom password-hashing code.
- **Trade-off:** Media uploads/downloads currently proxy through the Python backend rather than direct browser-to-bucket signed URLs, and composite queries require explicit indexes (`firestore.indexes.json`).

## 2026-12-11 — Render + Nginx + FastAPI Gateway for `HttpOnly` Cookie Auth *(Member 4)*
- **Decision:** Host behind Nginx + FastAPI (`Dockerfile`, `nginx.conf.template`, `auth_gateway.py`, `start.sh`) instead of relying solely on Streamlit Community Cloud's `window.sessionStorage` bridge.
- **Why:** Streamlit cannot set `HttpOnly; Secure` cookies directly; a same-origin gateway enables server-verified `HttpOnly` Firebase session cookies, login rate limiting, and immediate logout revocation.
- **Trade-off:** Hard browser reloads reset Streamlit's in-memory `st.session_state`, so active project selection is persisted per tab via `?project=<id>` (`browser_session.py`, `firebase_ui.py`) and re-verified on the server.

## 2026-12-12 — Dedicated FastAPI FFmpeg Worker (`scenesound-worker`) for Video Previews *(Members 3 & 5)*
- **Decision:** Offload FFmpeg audio/video rendering (`worker_service.py`, `Dockerfile.worker`, `mvp/preview_cache.py`) to a second Render service coordinated via Firestore `preview_cache` leases and `X-Worker-Secret`.
- **Why:** Prevents heavy FFmpeg CPU/memory usage from blocking or crashing the main Streamlit web service.
- **Trade-off:** Requires matching `SCENESOUND_WORKER_URL`, `WORKER_SHARED_SECRET`, and Firebase credentials on both Render services; `[FILL IN: Member 5 — confirm final worker scaling, timeout, and error-alerting trade-offs]`.

## Additional Team Decisions *(Placeholders)*
- **Editor architecture (`editing_workspace/`) — `[FILL IN: Member 2]`:** `[FILL IN: Date — why Web Audio / HTML component was chosen over Python-only editing, and trade-offs]`
- **Upload authorization & comparison (`cloud_storage.py`, `comparison_ui.py`) — `[FILL IN: Member 3]`:** `[FILL IN: Date — decision on server-proxied uploads vs. direct-to-bucket signed URLs, and comparison limits]`
- **Generation recovery & rate/spending controls — `[FILL IN: Member 5]`:** `[FILL IN: Date — why single-slot Firestore job tracking + daily UTC quota cap was chosen]`
