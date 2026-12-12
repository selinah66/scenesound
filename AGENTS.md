# AGENTS.md

One-page handbook for AI coding tools working on **SceneSound**.

## STACK
- **Front end / UI:** Streamlit (`app.py`, `studio_pages/`, `editing_workspace/`, `comparison_player/`, `ui/`)
- **Auth proxy & worker:** FastAPI + Nginx (`auth_gateway.py`, `worker_service.py`, `nginx.conf.template`, `start.sh`)
- **Database, auth & file storage:** Firebase Authentication (Email/Password + verified emails), Cloud Firestore (Native mode), private Firebase Cloud Storage (`firebase_backend.py`, `cloud_storage.py`, `firestore.rules`, `storage.rules`)
- **Local NLP & AI audio:** scikit-learn TF-IDF + rule-based helpers (`mvp/`) and Stability AI Stable Audio API (`mvp/audio.py`, `mvp/generation_jobs.py`)
- **Media & hosting:** FFmpeg/FFprobe (`scene_preview.py`, `mvp/preview_cache.py`), Docker + Render (`render.yaml`, `Dockerfile`, `Dockerfile.worker`)
- **Operations & monitoring:** `[FILL IN: Member 5 — error alerting tool and uptime monitor details]`

## COMMANDS
- **Run app locally:** `python -m streamlit run app.py`
- **Run offline regression tests:** `python tools/run_offline_tests.py`
- **Run full pytest suite:** `python -m pytest -q`
- **Run readiness & compatibility checks:** `python tools/check_project.py && python tests/check_merge_dependencies.py`
- **Sync editor tokens after editing `static/tokens.css`:** `python tools/sync_editor_tokens.py`
- **Deploy Firebase deny-all client rules:** `firebase deploy --only firestore:rules,storage`
- **Bootstrap first admin (CLI only):** `python tools/setup_first_admin.py --email admin@example.com`
- **Additional team commands:** `[FILL IN: Members 1, 2, 3, 5 — module-specific checks or worker/emulator commands]`

## RULES
- Read `docs/PRD.md`, `docs/ARCHITECTURE.md`, and `docs/FIRESTORE_SETUP.md` before changing routes, schemas, or permissions.
- Check sign-in (`require_user`), project ownership (`get_project`), and admin role (`require_admin`) on the server for every protected page and action.
- Add or update a test for every feature or bug fix; keep changes small and propose a plan first.
- Keep `browser_session.py` and `app.py` working in both `HttpOnly` cookie mode (`SCENESOUND_REQUIRE_HTTPONLY_COOKIE=1`) and `sessionStorage` mode, and keep `editing_workspace/frontend/tokens.css` synced with `static/tokens.css`.
- **Component-specific rules:** `[FILL IN: Members 1, 2, 3, 5 — rules for prompting, editor, uploads/comparison, and AI generation]`

## NEVER
- Never read, print, log, or commit secret keys, `.env`, `.streamlit/secrets.toml`, or service-account JSON.
- Never trust browser state, widget keys, or client-supplied `role` / `owner_id`.
- Never add new libraries without asking first, and never delete or weaken tests to make them pass.
- Never trigger Stable Audio API calls automatically on page load or auto-retry failed `POST` submissions.
- Never expose `bootstrap_first_admin` in the UI or relax `firestore.rules` / `storage.rules` to public access.
