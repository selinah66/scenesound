# Firestore setup, changes, and backup verification

SceneSound uses **Google Cloud Firestore (Native mode)** exclusively through its server-side Python backend (`firebase_backend.py`, `cloud_storage.py`, `project_state.py`, `mvp/generation_jobs.py`, `mvp/generation_usage.py`, `mvp/preview_cache.py`, and `worker_service.py`). Direct browser reads and writes are denied by `firestore.rules`.

---

## 1. Initial Firestore & Firebase setup

1. **Create / select a Firebase project** in the Firebase Console.
2. **Enable required services:**
   - **Authentication → Sign-in method:** Enable **Email/Password**.
   - **Firestore Database:** Create database in **Native mode** in your chosen region.
   - **Storage:** Enable Cloud Storage (keep the bucket private).
3. **Deploy deny-all client rules** (never use public `allow read, write: if true` rules):
   - [firestore.rules](../firestore.rules) denies all direct client reads/writes.
   - [storage.rules](../storage.rules) denies all direct client bucket access.
   ```bash
   firebase deploy --only firestore:rules,storage
   ```
4. **Create a Service Account key** (Firebase Console → Project Settings → Service accounts → **Generate new private key**):
   - **Local:** Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill `[firebase]` (`web_api_key`, `storage_bucket`, `service_account_json`).
   - **Render:** Set `FIREBASE_WEB_API_KEY`, `FIREBASE_STORAGE_BUCKET`, and `FIREBASE_SERVICE_ACCOUNT_JSON` (raw JSON `{...}` without TOML triple quotes) on `scenesound`, and `FIREBASE_STORAGE_BUCKET` + `FIREBASE_SERVICE_ACCOUNT_JSON` on `scenesound-worker`.
5. **Verify connectivity:**
   - **App admin diagnostics:** Sign in as an admin, open **Generation dashboard**, and click **Run readiness diagnostics** (`health_checks.service_checks` checks Firestore read and private Storage listing).
   - **Standalone local check:**
     ```bash
     python -m streamlit run diagnostics/firebase_connection_check.py
     ```
6. **Bootstrap the first admin** (after registering and verifying your email in the web app):
   ```bash
   python tools/setup_first_admin.py --email your-admin@example.com
   ```

---

## 2. Current Firestore collections and subcollections

| Path | Purpose | Written / checked by |
| --- | --- | --- |
| `profiles/{uid}` | User profile (`display_name`, `role`=`client`\|`admin`, `disabled`, timestamps) | `firebase_backend.py` (`_ensure_profile`, `require_admin`, `set_user_role`, `set_user_disabled`) |
| `scenesound_sessions/{sha256(token)}` | Revocable server sessions for token logins (`uid`, `expires_at`, `created_at`) | `firebase_backend.py` (`_create_session`, `_verify_server_session`, `sign_out`) |
| `revoked_session_cookies/{sha256(cookie)}` | Immediate invalidation list for logged-out `HttpOnly` session cookies | `firebase_backend.py` (`sign_out`, `require_user`) |
| `login_rate_limits/{sha256(kind:id)}` | Per-email and per-IP failed login counters & lockout (`count`, `window_start`, `locked_until`) | `firebase_backend.py` (`_check_login_rate_limit`, `_record_login_failure`) |
| `admin_audit_logs/{auto_id}` | Immutable record of admin bootstrap, role changes, and disable/enable actions | `firebase_backend.py` (`_write_admin_audit`, `list_admin_audit_logs`) |
| `projects/{project_id}` | Project metadata (`owner_id`, `title`, `created_at`, `comparison_selection`) | `firebase_backend.py`, `comparison_ui.py` |
| `projects/{project_id}/workspace/state` & `library` | Autosaved prompts, brief, revision history, and library bins/names (no binary media) | `project_state.py` |
| `projects/{project_id}/media/{media_id}` | Content-addressed audio/video metadata (`storage_path`, `sha256`, `size_bytes`, `kind`, `mime`) | `cloud_storage.py` |
| `projects/{project_id}/generation/current` | Single durable Stable Audio job slot per project | `mvp/generation_jobs.py` |
| `projects/{project_id}/preview_cache/{cache_key}` | FFmpeg preview cache lease & result (`lease_id`, `lease_until`, `media_id`, `error`) | `mvp/preview_cache.py`, `worker_service.py` |
| `generation_attempts/{attempt_id}` | Audit history of AI generation submissions and statuses | `mvp/generation_jobs.py`, `mvp/generation_usage.py` |
| `generation_daily_usage/{day}_{sha256(uid)}` | Per-user daily UTC generation counter | `mvp/generation_usage.py`, `mvp/generation_jobs.py` |

---

## 3. How to make Firestore changes safely

1. **Additive, backward-compatible schema changes:**
   - Read optional fields defensively with `.get("field", default)` so older project/user documents keep working without downtime.
   - Enforce field allowlists, types, and lengths in Python (`audio_metadata.py`, `project_state.py`, `firebase_backend.py`)—never persist raw passwords, API keys, or client-supplied `role` / `owner_id`.
2. **Rules & composite indexes:**
   - All current queries (`projects`, `media`, `profiles`, `scenesound_sessions`, `admin_audit_logs`, `generation_attempts`, `generation_daily_usage`) are single-field `where(...)` or `order_by(...)` queries, which use Firestore's automatic single-field indexes.
   - [firebase.json](../firebase.json) wires [firestore.rules](../firestore.rules), [firestore.indexes.json](../firestore.indexes.json), and [storage.rules](../storage.rules) together, and `firestore.indexes.json` pre-defines composite indexes for `projects` (`owner_id + created_at`), `media` (`kind + created_at`), and `generation_attempts` (`owner_id + updated_at`, `status + updated_at`).
   - Validate the config offline or print deploy/backup commands with `python tools/firestore_backup_ops.py`, and deploy with `firebase deploy --only firestore:rules,firestore:indexes,storage`.
   - Keep `firestore.rules` denying all direct client traffic (`allow read, write: if false`).
3. **Test against the local Firestore emulator before merging:**
   ```bash
   FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 python -m pytest tests/test_generation_recovery.py
   ```
   *(And with Auth + Storage emulators running, run `tests/test_media_flow.py`.)*

---

## 4. How to verify backup and restore

SceneSound supports two layers of backup/restore: **portable project ZIP archives** (`project_backup.py`) and **database-level Firestore backups** (Google Cloud / Firebase).

### A. Project-level backup & restore (`project_backup.py`)

1. **Automated offline checks** (validates ZIP manifest schema, SHA-256 checksums, path-traversal blocking, role/secret stripping, and non-overwriting restore):
   ```bash
   python -m pytest tests/test_release_backend.py tests/test_backup_rendering.py -v
   ```
2. **Live round-trip check against Firebase** *(the backup UI panel is intentionally hidden in `project_tools_ui.py` per [root README](../README.md#known-limitations), so run this check from Python with a test account)*:
   ```python
   from firebase_backend import sign_in, get_project
   from project_backup import export_project, inspect_backup, restore_project
   from project_state import load_document
   from cloud_storage import list_media

   session = sign_in("tester@example.test", "your-test-password")
   archive = export_project(session, "<existing_project_id>")

   # 1. Verify archive integrity and ensure no secrets/roles/sessions are exported.
   manifest, files = inspect_backup(archive)
   assert "owner_id" not in manifest and "session" not in manifest

   # 2. Restore into a brand-new project (never overwrites the original project).
   restored_id = restore_project(session, archive, title="Backup Restore Verification")
   assert restored_id != "<existing_project_id>"
   assert get_project(session, restored_id)["title"] == "Backup Restore Verification"

   # 3. Confirm workspace state, library labels, and media files all restored.
   state, _ = load_document(session, restored_id)
   library, _ = load_document(session, restored_id, "library")
   media = list_media(session, restored_id)
   print("Restored media count:", len(media), "History items:", len(state.get("history", [])))
   ```
3. **Tamper & ownership isolation checks:**
   - Passing a modified ZIP byte to `inspect_backup(...)` must raise `BackendError` (*checksum verification*).
   - Calling `export_project(other_user_session, "<existing_project_id>")` must raise `BackendError` (*access denied*).

### B. Database-level Firestore backups (Google Cloud)

1. **Enable scheduled Firestore backups** (Google Cloud Console → **Firestore → Backups**, or via `gcloud`):
   ```bash
   gcloud firestore backups schedules create \
     --database='(default)' \
     --recurrence=daily \
     --retention=7d
   ```
2. **Verify a full export + restore test** into a **separate** disposable test database/project (never import directly over production):
   ```bash
   # Export to a private GCS backup bucket
   gcloud firestore export gs://<your-backup-bucket>/firestore-backup-$(date +%F)

   # Test restoring into a separate staging/test project or named database
   gcloud firestore import gs://<your-backup-bucket>/firestore-backup-YYYY-MM-DD \
     --project=<your-staging-project-id>
   ```
3. Confirm restored collections (`profiles`, `projects`, `generation_attempts`, `generation_daily_usage`) are readable via `firebase_backend.py` in the staging project.

### C. Recorded backup/restore verification results

| Check | Status | Notes |
| --- | --- | --- |
| **Offline Firebase config & index validation** (`tools/firestore_backup_ops.py --check-config`, `tests/test_release_backend.py`) | **PASSED (offline)** | Validated `firebase.json`, `firestore.indexes.json` (4 composite index definitions), and deny-all `firestore.rules` / `storage.rules`. |
| **Offline project ZIP export + restore into separate project ID** (`tests/test_release_backend.py`: `test_export_and_restore_into_separate_test_project`, `test_backup_validates_all_files_before_creating_project`, `test_bad_checksum_is_rejected`, `test_backup_cannot_restore_roles_or_ownership`) | **PASSED (simulated backend)** | Verified `export_project` → `inspect_backup` (SHA-256 + no secrets/roles) → `restore_project` creates a distinct `restored_id` without overwriting the source project, restores workspace state, library bins/names, and media, and blocks cross-user export. |
| **Live Firebase index deploy, `gcloud` backup schedule & staging restore** | **PASSED (2026-12-13 UTC)** | Deployed `firestore.rules`, `firestore.indexes.json`, and `storage.rules` to `tac459-scenesound`; verified active daily 7-day backup schedule (`ab9e914e-d11a-48e7-b7d5-a7b0562ba76e`, `604800s`); exported `(default)` (`2026-12-13T00:23:49Z`) to private bucket `tac459-scenesound-firestore-backups`; imported into separate disposable Native database `staging-restore-test` (`nam5`) cleanly (`done`) and deleted `staging-restore-test` afterward (`2026-12-13T00:30:40Z`) without affecting `(default)`. |
