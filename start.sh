#!/usr/bin/env bash
set -euo pipefail

export PORT="${PORT:-10000}"
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
MAX_UPLOAD_MB="${SCENESOUND_MAX_VIDEO_MB:-25}"

# Generate .streamlit/secrets.toml from Render environment variables unless
# a Secret File is already mounted at /app/.streamlit/secrets.toml.
if [ ! -f /app/.streamlit/secrets.toml ]; then
  python - <<'PY'
import json
import os
from pathlib import Path

lines = []
if api_key := os.environ.get("STABILITY_API_KEY"):
    lines.append(f"STABILITY_API_KEY = {json.dumps(api_key)}")
if limit := os.environ.get("SCENESOUND_DAILY_GENERATION_LIMIT"):
    try:
        lines.append(f"SCENESOUND_DAILY_GENERATION_LIMIT = {int(limit)}")
    except ValueError:
        pass
if cookie_req := os.environ.get("SCENESOUND_REQUIRE_HTTPONLY_COOKIE"):
    lines.append(f"SCENESOUND_REQUIRE_HTTPONLY_COOKIE = {json.dumps(cookie_req)}")
if cookie_name := os.environ.get("SCENESOUND_SESSION_COOKIE_NAME"):
    lines.append(f"SCENESOUND_SESSION_COOKIE_NAME = {json.dumps(cookie_name)}")

fb_lines = []
if web_api_key := os.environ.get("FIREBASE_WEB_API_KEY"):
    fb_lines.append(f"web_api_key = {json.dumps(web_api_key)}")
if bucket := os.environ.get("FIREBASE_STORAGE_BUCKET"):
    fb_lines.append(f"storage_bucket = {json.dumps(bucket)}")
if sa_json := os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON"):
    fb_lines.append(f"service_account_json = {json.dumps(sa_json)}")

if fb_lines:
    lines.append("")
    lines.append("[firebase]")
    lines.extend(fb_lines)

if lines:
    target = Path("/app/.streamlit/secrets.toml")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
fi

envsubst '${PORT}' < /app/nginx.conf.template > /etc/nginx/conf.d/default.conf

uvicorn auth_gateway:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 20 --no-access-log &
AUTH_PID=$!

streamlit run app.py \
  --server.port 8501 \
  --server.address 127.0.0.1 \
  --server.headless true \
  --server.fileWatcherType none \
  --server.maxUploadSize "${MAX_UPLOAD_MB}" \
  --browser.gatherUsageStats false &
STREAMLIT_PID=$!

nginx -g 'daemon off;' &
NGINX_PID=$!

cleanup() {
  kill "${AUTH_PID}" "${STREAMLIT_PID}" "${NGINX_PID}" 2>/dev/null || true
}
trap cleanup SIGTERM SIGINT

# Exit if any core process stops so Render restarts the container.
wait -n "${AUTH_PID}" "${STREAMLIT_PID}" "${NGINX_PID}"
STATUS=$?
cleanup
wait || true
exit "${STATUS}"
