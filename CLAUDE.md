# CLAUDE.md

Claude Code project instructions for **SceneSound** (mirrors `AGENTS.md`).

## STACK
- **Front end / UI:** Streamlit (`app.py`, `studio_pages/`, `editing_workspace/`, `comparison_player/`, `ui/`)
- **Auth proxy & worker:** FastAPI + Nginx (`auth_gateway.py`, `worker_service.py`, `nginx.conf.template`, `start.sh`)
- **Database, auth & file storage:** Firebase Authentication (Email/Password + email verification), Cloud Firestore (Native mode), private Firebase Cloud Storage (`firebase_backend.py`, `cloud_storage.py`, `firestore.rules`, `storage.rules`)
- **Local NLP & AI audio:** scikit-learn TF-IDF + rule-based NLP (`mvp/`) and Stability AI Stable Audio API (`mvp/audio.py`, `mvp/generation_jobs.py`)
- **Media & hosting:** FFmpeg/FFprobe (`scene_preview.py`, `mvp/preview_cache.py`), Docker + Render (`render.yaml`, `Dockerfile`, `Dockerfile.worker`)
- **Operations and monitoring.** GitHub Actions probes Streamlit, the auth gateway, and the preview worker twice hourly. A failing service opens an incident issue. Runtime failures and API usage can post to dedicated issues. [Render monitoring and dashboard setup](docs/RELEASE_SETUP.md#render-monitoring)

## COMMANDS
- **Run app locally:** `python -m streamlit run app.py`
- **Run offline tests:** `python tools/run_offline_tests.py`
- **Run full pytest suite:** `python -m pytest -q`
- **Run readiness & compatibility checks:** `python tools/check_project.py && python tests/check_merge_dependencies.py`
- **Sync editor tokens (`static/tokens.css`):** `python tools/sync_editor_tokens.py`
- **Deploy Firebase rules:** `firebase deploy --only firestore:rules,storage`
- **Bootstrap first admin (CLI only):** `python tools/setup_first_admin.py --email admin@example.com`

## RULES
- Read `docs/PRD.md`, `docs/ARCHITECTURE.md`, and `docs/FIRESTORE_SETUP.md` before changing data models or routes.
- Verify sign-in (`require_user`), project ownership (`get_project`), and admin role (`require_admin`) on the server for every private/admin request.
- Plan first, make small changes, and add a regression test for every change.
- Preserve both `HttpOnly` cookie auth and `sessionStorage` auth modes, and keep `editing_workspace/frontend/tokens.css` synced with `static/tokens.css`.
- **Generation recovery.** Restore the saved attempt on refresh. Poll its provider ID, reuse completed media, and preserve the quota reservation when acceptance is uncertain. [Worker and spending decisions](docs/DECISIONS.md)
- **Component-specific rules:** `[FILL IN: Members 1, 2, 3 — component rules]`

## NEVER
- Never read, print, log, or commit secret keys, `.env`, `.streamlit/secrets.toml`, or service-account JSON.
- Never trust browser values or client-supplied `role` / `owner_id`.
- Never add new packages without asking, and never delete or skip tests to make checks pass.
- Never submit Stable Audio generation on page load or auto-retry failed `POST` requests.
- Never expose admin bootstrap in the UI or open `firestore.rules` / `storage.rules` to direct client access.

See [AGENTS.md](AGENTS.md) for UI style, product behavior, and API guidance.
