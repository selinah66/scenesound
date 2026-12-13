# SceneSound Architecture

This document summarizes SceneSound's integrated components across the team, its request/data flow, and its security and storage boundaries.

## System Overview

```mermaid
flowchart LR
    Browser["Browser (Untrusted Client)"]
    subgraph WebService["Render Web Service (scenesound)"]
        Nginx["Nginx Reverse Proxy (:PORT)"]
        AuthGW["FastAPI Auth Gateway (auth_gateway.py :8000)\n/auth/login, /auth/signup, /auth/resend-verification, /auth/reset-password, /auth/logout"]
        Streamlit["Streamlit Studio App (app.py :8501)\nHome, Steps 1-3, Editor, Compare, Admin"]
        Nginx -->|/auth/*| AuthGW
        Nginx -->|/| Streamlit
    end
    subgraph WorkerService["Render Media Worker (scenesound-worker)"]
        Worker["FastAPI Worker (worker_service.py)\n/render-preview, /health\nFFmpeg + FFprobe"]
    end
    subgraph External["External Services (Server-to-Server Only)"]
        FBAuth["Firebase Authentication\nEmail/Password + Session Cookies"]
        Firestore["Cloud Firestore (Native)\nprofiles, projects, jobs, quotas, audit logs"]
        Bucket["Private Cloud Storage Bucket\nusers/{uid}/projects/{pid}/media/*"]
        StableAudio["Stability AI API\nStable Audio 3 (MP3)"]
    end

    Browser -->|HTTPS + HttpOnly Cookie + ?project=id| Nginx
    AuthGW --> FBAuth
    AuthGW --> Firestore
    Streamlit --> FBAuth
    Streamlit --> Firestore
    Streamlit --> Bucket
    Streamlit -->|POST /v2beta/audio/...| StableAudio
    Streamlit -->|POST /render-preview + X-Worker-Secret| Worker
    Worker --> Firestore
    Worker --> Bucket
```

## Team Component Responsibilities

| Layer | Modules | Responsibility |
| --- | --- | --- |
| **Entry & Studio Pages** | `app.py`, `studio_pages/` (`home.py`, `scene.py`, `generate.py`, `preview.py`, `edit.py`, `compare.py`, `revisions.py`), `studio_state.py`, `ui/` | Public Home, 3-step studio workflow, optional Editor/Compare routing, and project-scoped UI state |
| **Auth, Sessions & Admin** | `auth_gateway.py`, `firebase_backend.py`, `firebase_ui.py`, `browser_session.py`, `rate_limits.py`, `admin_generation_ui.py`, `tools/setup_first_admin.py` | Verified Email/Password sign-up/sign-in, password reset, login/page/upload rate limiting, `HttpOnly` cookie sessions (`?project=` reload recovery), logout invalidation, owner profile editing, server-side role guards, first-admin CLI bootstrap, role changes, account disabling, and audit logging |
| **Local NLP & Prompting** | `mvp/mood.py`, `mvp/nlp.py`, `mvp/prompts.py`, `mvp/refinement.py`, `mvp/iteration.py`, `data/sound_descriptions.csv` | Deterministic TF-IDF mood suggestion and reference retrieval, prompt assembly/validation, and rule-based feedback revisions (zero external LLM calls) |
| **AI Generation & Quotas** | `mvp/audio.py`, `mvp/generation_jobs.py`, `mvp/generation_usage.py`, `generation_ui.py` | Explicit Stable Audio 3 submission, single-slot durable job tracking, per-user daily UTC quota enforcement, and cross-session recovery |
| **Storage & Persistence** | `cloud_storage.py`, `project_state.py`, `project_backup.py`, `media_autosave.py`, `audio_metadata.py`, `firestore.rules`, `storage.rules` | Content-addressed private media storage, optimistic workspace/library autosaving, metadata contract validation, ZIP project export/restore, and deny-all client rules |
| **Editor, Comparison & Preview** | `editing_workspace/`, `comparison_player/`, `comparison_ui.py`, `scene_preview.py`, `video_preview_ui.py`, `mvp/preview_cache.py`, `worker_service.py`, `download_ui.py` | Web Audio multitrack editor, synchronized multi-version video comparison, FFmpeg/FFprobe muxing (in-process or via `scenesound-worker`), and safe export naming |

## Request & Security Flow

1. **Authentication & Session Persistence:**
   - Behind Nginx (`nginx.conf.template`, `start.sh`), `/auth/*` routes to FastAPI (`auth_gateway.py`), which enforces email verification, checks per-email/per-IP login rate limits and per-visitor page rate limits (`rate_limits.py` + Nginx `limit_req`), mints a Firebase session cookie, and sets `HttpOnly; Secure; SameSite=Lax`.
   - `browser_session.py` reads the cookie from `st.context.cookies` (and `?project=<id>` from `st.query_params` on reload) without writing credentials to `sessionStorage` when `SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1`.
   - On logout, `sign_out` deletes the server session or records the cookie in `revoked_session_cookies` and calls `auth.revoke_refresh_tokens(uid)`.
2. **Authorization & Data Isolation:**
   - Every private operation calls `require_user` and `get_project(session, project_id)` to verify `owner_id == claims["uid"]` on the server.
   - Every admin action calls `require_admin(session)` to re-read `profiles/{uid}.role == "admin"` from Firestore and logs mutations to `admin_audit_logs`.
   - Direct client reads/writes to Firestore and Cloud Storage are denied by `firestore.rules` and `storage.rules`; `cloud_storage.py` enforces per-user upload rate limits (`10`/min).
3. **AI Generation & Video Preview Worker:**
   - `STABILITY_API_KEY` stays server-side; `submit()` reserves daily allowance and tracks one slot in `projects/{pid}/generation/current` before sending a single `POST` to Stability AI.
   - When `SCENESOUND_WORKER_URL` is configured, `build_project_preview()` claims a lease in `projects/{pid}/preview_cache/{cache_key}` and dispatches FFmpeg rendering to `worker_service.py` with `X-Worker-Secret`.

## Firestore & Storage Data Model

| Store | Path / Collection | Contents |
| --- | --- | --- |
| **Firestore** | `profiles/{uid}` | `display_name`, `role` (`client` \| `admin`), `disabled`, timestamps |
| **Firestore** | `scenesound_sessions/{sha256}` | Revocable token-mode server sessions (`uid`, `expires_at`) |
| **Firestore** | `revoked_session_cookies/{sha256}` | Invalidated `HttpOnly` session cookies |
| **Firestore** | `login_rate_limits/{sha256}` | Per-email and per-IP failed login counters & lockout window |
| **Firestore** | `admin_audit_logs/{auto_id}` | Immutable admin bootstrap, role-change, and disable/enable events |
| **Firestore** | `projects/{project_id}` | `owner_id`, `title`, `created_at`, `comparison_selection` |
| **Firestore** | `projects/{project_id}/workspace/state` & `library` | Autosaved brief, prompts, revision history, and library bins/names |
| **Firestore** | `projects/{project_id}/media/{media_id}` | Content-addressed media metadata (`storage_path`, `sha256`, `size_bytes`, `kind`, `mime`) |
| **Firestore** | `projects/{project_id}/generation/current` | Single durable Stable Audio job slot per project |
| **Firestore** | `projects/{project_id}/preview_cache/{key}` | Worker lease (`lease_id`, `lease_until`), `media_id`, or `error` |
| **Firestore** | `generation_attempts/{attempt_id}` | Audit history of AI generation submissions (`owner_id`, `status`, `charged`) |
| **Firestore** | `generation_daily_usage/{day}_{uid_hash}` | Per-user daily UTC generation counter (`used`) |
| **Firestore** | `provider_usage_events/{event_id}`, `provider_usage_completions/{attempt_id}` | Per-call telemetry and first-receipt credit estimates |
| **Cloud Storage** | `users/{uid}/projects/{pid}/media/{id}.{ext}` | Private `.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.mp4` files |

## Team Inputs & Pending Confirmations *(Placeholders)*
- **Media intake and preview.** With `SCENESOUND_DIRECT_UPLOADS=1`, Streamlit calls `cloud_storage._context` before signing and again before completion. Member 4's `get_project` verifies the session and owner. Only the browser's PUT goes directly to a random staging object. The server pins the object generation, checks size and content type, decodes the file, and removes that generation. Normal autosave independently checks access and stores the validated bytes under the project media ID. Firestore records use the existing media schema. The worker receives durable media IDs, never upload URLs. See [limits and rollout](../README.md#private-media-uploads).
- **Member 5 (generation and operations).** The Render Blueprint sets four generations per verified user per UTC day. The deployed value and shared provider budget require release verification. Stable Audio processes generation asynchronously. The FFmpeg worker uses a six-minute preview reservation. The web caller waits up to 190 seconds after acceptance and retains the reservation on an ambiguous dispatch or polling timeout. Matching retries reuse the result or can reclaim an expired lease. GitHub Actions checks all three health endpoints at minutes 07 and 37. Runtime errors can post to a separate subscribed issue. [Worker and generation decisions](DECISIONS.md) · [Alert setup](RELEASE_SETUP.md#render-monitoring)
