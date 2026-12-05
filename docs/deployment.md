# SceneSound Studio — Deployment & Safeguards Guide

This document covers local development, Railway deployment (single-instance),
persistent usage quota storage, and API cost safeguards for SceneSound Prototype 2.

---

## 1. Local development

```bash
# From the repository root (scenesound/)
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py --server.port 8502
```

Open http://localhost:8502. The app starts in **Offline Demo** mode — no API
keys or Stability AI credits are needed to explore the full iteration workflow.

### Optional local secrets (`.streamlit/secrets.toml`)

Create `.streamlit/secrets.toml` (already git-ignored):

```toml
# Keep "false" unless actively testing live generation
LIVE_GENERATION_ENABLED = "false"

# Stability AI — required only for Live Stable Audio mode
STABILITY_API_KEY = "sk-..."

# Optional: require testers to enter this passcode before live generation
INVITE_PASSCODE = ""

# Optional: Gemini API key for LLM-powered refinement (Live mode only)
# If unset or in Offline Demo mode, the app uses the offline rule-based interpreter
GEMINI_API_KEY = ""

# Optional: override where global usage quota files are stored (defaults to tmp/)
QUOTA_STORAGE_DIR = ""
```

---

## 2. Railway deployment (single-instance)

This repository includes `railway.toml`, `Procfile`, and `.streamlit/config.toml`
so Railway can build and start SceneSound with zero extra system dependencies.

### Step-by-step setup

1. **Create a Railway service** from this GitHub repository on branch
   `prototype-2-cici-and-beamlak` (only after team/instructor approval to push).
2. **Keep replicas set to `1`** (single application instance). The file-locked
   quota counters (`fcntl.flock`) are designed for single-instance hosting.
3. **Startup & Health Check** (configured automatically via `railway.toml`):
   - **Start command:** `sh -c 'python3 -m streamlit run app.py --server.port ${PORT:-8502} --server.address 0.0.0.0 --server.headless true'`
   - **Health check path:** `/_stcore/health`
4. **Add a Persistent Volume** (recommended whenever live APIs are enabled):
   - Attach a Railway Volume mounted at `/data`.
   - Set `QUOTA_STORAGE_DIR=/data` so `live_usage_quota.json` and
     `llm_usage_quota.json` survive container restarts and redeploys.
5. **Configure Railway Environment Variables** (Variables tab):

| Variable | Required | Recommended Value | Purpose |
|---|---|---|---|
| `LIVE_GENERATION_ENABLED` | No | `false` (public) / `true` (invited test) | Master switch for live APIs |
| `STABILITY_API_KEY` | Live audio only | Your Stability AI key | Stable Audio 3.0 requests |
| `INVITE_PASSCODE` | Recommended if live | A private team passcode | Gates live audio & Gemini calls |
| `GEMINI_API_KEY` | Optional | Your Gemini key | Optional LLM refinement in Live mode |
| `QUOTA_STORAGE_DIR` | Recommended on Railway | `/data` | Persistent volume path for quota files |

> **Important:** You do **not** need `.streamlit/secrets.toml` on Railway.
> `mvp/safeguards.py` reads Railway environment variables first and falls back to
> `st.secrets` locally without crashing if `secrets.toml` is absent.

---

## 3. API spending safeguards

| Safeguard | Implementation |
|---|---|
| Offline Demo by default | Starts on `Offline Demo`; never calls Stability AI or Gemini even if keys exist |
| Live generation disabled by default | `LIVE_GENERATION_ENABLED` defaults to `false` |
| Invite-only tester passcode | `INVITE_PASSCODE` verified with constant-time `hmac.compare_digest` |
| Atomic pre-submission reservation | `reserve_live_access` / `reserve_llm_access` lock (`fcntl.flock`) and reserve a slot **before** calling external APIs |
| Conservative error handling | Reserved slots are not refunded on network timeouts or uncertain API failures |
| Fail-closed quota storage | If persistent quota storage is unreadable, corrupted, or unwritable, live calls are blocked |
| Clear session isolation | `Clear session` resets UI/audio/video state without resetting global quota files |
| No auto-retry on POST failure | `mvp/audio.py` never retries a `POST` request |

---

## 4. Running offline tests

```bash
python3 -m unittest discover -s tests -v
```

All tests run offline with mocked APIs and consume zero Stability AI or Gemini credits.
