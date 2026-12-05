"""API usage safeguards, tester access control, and file-backed shared quota tracking."""

from __future__ import annotations

import hmac
import json
import os
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None

DEFAULT_QUOTA_DIR = Path(__file__).resolve().parents[1] / "tmp"
DEFAULT_QUOTA_PATH = DEFAULT_QUOTA_DIR / "live_usage_quota.json"
DEFAULT_LLM_QUOTA_PATH = DEFAULT_QUOTA_DIR / "llm_usage_quota.json"


class QuotaStorageError(RuntimeError):
    """Raised when persistent quota storage cannot be read, locked, or updated safely."""


def get_quota_dir() -> Path:
    """Return the configured persistent quota directory, defaulting to repo tmp/."""
    configured = get_config_value("QUOTA_STORAGE_DIR")
    if configured:
        return Path(configured)
    return DEFAULT_QUOTA_DIR


def get_live_quota_path() -> Path:
    """Return the resolved path for the Stability AI global quota file."""
    return get_quota_dir() / "live_usage_quota.json"


def get_llm_quota_path() -> Path:
    """Return the resolved path for the Gemini LLM global quota file."""
    return get_quota_dir() / "llm_usage_quota.json"


def get_config_value(name: str, default: str = "") -> str:
    """Read a config value from os.environ or st.secrets without crashing if secrets.toml is absent."""
    env_val = os.environ.get(name)
    if env_val is not None and str(env_val).strip():
        return str(env_val).strip()

    try:
        import streamlit as st

        secret_val = st.secrets.get(name)
        if secret_val is not None and str(secret_val).strip():
            return str(secret_val).strip()
    except Exception:
        pass

    return default


def get_bool_config(name: str, default: bool = False) -> bool:
    """Read a boolean configuration flag from environment variables or Streamlit secrets."""
    raw = get_config_value(name, "true" if default else "false")
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_quota_payload(raw: str) -> dict:
    if not raw:
        return {"total_generations": 0, "last_request_ts": 0.0}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise QuotaStorageError("Quota storage payload must be a JSON object.")
    total = int(data.get("total_generations", 0))
    last_ts = float(data.get("last_request_ts", 0.0))
    if total < 0 or last_ts < 0:
        raise QuotaStorageError("Quota values cannot be negative.")
    return {"total_generations": total, "last_request_ts": last_ts}


def _read_quota_strict(path: Path) -> dict:
    if not path.exists():
        return {"total_generations": 0, "last_request_ts": 0.0}
    try:
        raw = path.read_text(encoding="utf-8").strip()
        return _parse_quota_payload(raw)
    except (OSError, ValueError, TypeError, QuotaStorageError) as exc:
        raise QuotaStorageError("Quota storage is unreadable or corrupted.") from exc


def _read_quota_unlocked(path: Path) -> dict:
    try:
        return _read_quota_strict(path)
    except QuotaStorageError:
        return {"total_generations": 0, "last_request_ts": 0.0}


def get_quota_snapshot(quota_path: Path = DEFAULT_QUOTA_PATH) -> dict:
    """Read current shared live-generation usage count without modifying it."""
    return _read_quota_unlocked(quota_path)


def record_live_generation(
    quota_path: Path = DEFAULT_QUOTA_PATH,
    *,
    now: float | None = None,
) -> dict:
    """Atomically increment the shared live-generation counter and timestamp."""
    quota_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = time.time() if now is None else float(now)

    with open(quota_path, "a+", encoding="utf-8") as handle:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            handle.seek(0)
            raw = handle.read().strip()
            current = json.loads(raw) if raw else {}
        except (ValueError, TypeError):
            current = {}

        updated = {
            "total_generations": int(current.get("total_generations", 0)) + 1,
            "last_request_ts": timestamp,
        }
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps(updated))
        handle.flush()
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return updated


def _check_access_common(
    *,
    live_enabled: bool,
    has_api_key: bool,
    missing_key_msg: str,
    disabled_msg: str,
    invite_passcode: str | None,
    entered_passcode: str | None,
    passcode_msg: str,
    session_count: int,
    max_session_count: int,
    session_limit_msg: str,
    global_cap: int,
    global_cap_msg: str,
    cooldown_seconds: int,
    quota_path: Path,
    now: float | None = None,
) -> tuple[bool, str]:
    if not live_enabled:
        return False, disabled_msg
    if not has_api_key:
        return False, missing_key_msg

    expected_code = str(invite_passcode or "").strip()
    provided_code = str(entered_passcode or "").strip()
    if expected_code and not hmac.compare_digest(
        provided_code.encode("utf-8"),
        expected_code.encode("utf-8"),
    ):
        return False, passcode_msg

    if session_count >= max_session_count:
        return False, session_limit_msg

    try:
        snapshot = _read_quota_strict(quota_path)
    except QuotaStorageError:
        return (
            False,
            "Live generation is paused because persistent usage quota storage is unavailable or corrupted.",
        )

    if snapshot["total_generations"] >= global_cap:
        return False, global_cap_msg.format(
            used=snapshot["total_generations"], cap=global_cap
        )

    current_time = time.time() if now is None else float(now)
    elapsed = current_time - snapshot["last_request_ts"]
    if snapshot["last_request_ts"] > 0 and elapsed < cooldown_seconds:
        remaining = max(1, int(round(cooldown_seconds - elapsed)))
        return (
            False,
            f"Rate limit safeguard: please wait {remaining}s before submitting another request.",
        )

    return True, "Live generation unlocked."


def _reserve_access_atomic(
    *,
    live_enabled: bool,
    has_api_key: bool,
    missing_key_msg: str,
    disabled_msg: str,
    invite_passcode: str | None,
    entered_passcode: str | None,
    passcode_msg: str,
    session_count: int,
    max_session_count: int,
    session_limit_msg: str,
    global_cap: int,
    global_cap_msg: str,
    cooldown_seconds: int,
    quota_path: Path,
    now: float | None = None,
) -> tuple[bool, str]:
    """Validate access controls and atomically reserve one global quota slot before API calls."""
    if not live_enabled:
        return False, disabled_msg
    if not has_api_key:
        return False, missing_key_msg

    expected_code = str(invite_passcode or "").strip()
    provided_code = str(entered_passcode or "").strip()
    if expected_code and not hmac.compare_digest(
        provided_code.encode("utf-8"),
        expected_code.encode("utf-8"),
    ):
        return False, passcode_msg

    if session_count >= max_session_count:
        return False, session_limit_msg

    timestamp = time.time() if now is None else float(now)
    try:
        quota_path.parent.mkdir(parents=True, exist_ok=True)
        with open(quota_path, "a+", encoding="utf-8") as handle:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                handle.seek(0)
                current = _parse_quota_payload(handle.read().strip())
                if current["total_generations"] >= global_cap:
                    return False, global_cap_msg.format(
                        used=current["total_generations"], cap=global_cap
                    )
                elapsed = timestamp - current["last_request_ts"]
                if current["last_request_ts"] > 0 and elapsed < cooldown_seconds:
                    remaining = max(1, int(round(cooldown_seconds - elapsed)))
                    return (
                        False,
                        f"Rate limit safeguard: please wait {remaining}s before submitting another request.",
                    )
                updated = {
                    "total_generations": current["total_generations"] + 1,
                    "last_request_ts": timestamp,
                }
                handle.seek(0)
                handle.truncate()
                handle.write(json.dumps(updated))
                handle.flush()
            finally:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except (OSError, ValueError, TypeError, QuotaStorageError):
        return (
            False,
            "Live generation is paused because persistent usage quota storage is unavailable.",
        )

    return True, "Live generation unlocked."


def evaluate_live_access(
    *,
    live_enabled: bool,
    has_api_key: bool,
    invite_passcode: str | None,
    entered_passcode: str | None,
    session_count: int,
    max_session_generations: int = 5,
    global_generation_cap: int = 25,
    cooldown_seconds: int = 5,
    has_pending_job: bool = False,
    quota_path: Path = DEFAULT_QUOTA_PATH,
    now: float | None = None,
) -> tuple[bool, str]:
    """Return (allowed, reason) before allowing a live Stable Audio API submission."""
    if has_pending_job and live_enabled and has_api_key:
        return (
            False,
            "A Stable Audio request is already in progress. Check its status before starting another.",
        )
    return _check_access_common(
        live_enabled=live_enabled,
        has_api_key=has_api_key,
        disabled_msg=(
            "Live Stable Audio generation is disabled for unrestricted public access. "
            "Enable LIVE_GENERATION_ENABLED in server secrets/config for invited testing, "
            "or explore the full workflow in Offline Demo mode."
        ),
        missing_key_msg=(
            "STABILITY_API_KEY is not configured in server secrets or environment variables. "
            "Use Offline Demo mode or configure .streamlit/secrets.toml."
        ),
        invite_passcode=invite_passcode,
        entered_passcode=entered_passcode,
        passcode_msg="Enter the invited tester passcode to unlock Live Stable Audio generation.",
        session_count=session_count,
        max_session_count=max_session_generations,
        session_limit_msg=(
            f"Session limit reached ({session_count}/{max_session_generations} live generations). "
            "Continue exploring in Offline Demo mode."
        ),
        global_cap=global_generation_cap,
        global_cap_msg=(
            "Shared demo budget cap reached ({used}/{cap}). "
            "Live generation is paused to protect API credits."
        ),
        cooldown_seconds=cooldown_seconds,
        quota_path=quota_path,
        now=now,
    )


def reserve_live_access(
    *,
    live_enabled: bool,
    has_api_key: bool,
    invite_passcode: str | None,
    entered_passcode: str | None,
    session_count: int,
    max_session_generations: int = 5,
    global_generation_cap: int = 25,
    cooldown_seconds: int = 5,
    has_pending_job: bool = False,
    quota_path: Path | None = None,
    now: float | None = None,
) -> tuple[bool, str]:
    """Fail-closed atomic check + slot reservation before submitting a Stability AI request."""
    if has_pending_job and live_enabled and has_api_key:
        return (
            False,
            "A Stable Audio request is already in progress. Check its status before starting another.",
        )
    resolved_path = quota_path if quota_path is not None else get_live_quota_path()
    return _reserve_access_atomic(
        live_enabled=live_enabled,
        has_api_key=has_api_key,
        disabled_msg=(
            "Live Stable Audio generation is disabled for unrestricted public access. "
            "Enable LIVE_GENERATION_ENABLED in server secrets/config for invited testing, "
            "or explore the full workflow in Offline Demo mode."
        ),
        missing_key_msg=(
            "STABILITY_API_KEY is not configured in server secrets or environment variables. "
            "Use Offline Demo mode or configure .streamlit/secrets.toml."
        ),
        invite_passcode=invite_passcode,
        entered_passcode=entered_passcode,
        passcode_msg="Enter the invited tester passcode to unlock Live Stable Audio generation.",
        session_count=session_count,
        max_session_count=max_session_generations,
        session_limit_msg=(
            f"Session limit reached ({session_count}/{max_session_generations} live generations). "
            "Continue exploring in Offline Demo mode."
        ),
        global_cap=global_generation_cap,
        global_cap_msg=(
            "Shared demo budget cap reached ({used}/{cap}). "
            "Live generation is paused to protect API credits."
        ),
        cooldown_seconds=cooldown_seconds,
        quota_path=resolved_path,
        now=now,
    )


def reserve_llm_access(
    *,
    live_enabled: bool,
    has_api_key: bool,
    invite_passcode: str | None,
    entered_passcode: str | None,
    session_count: int,
    max_session_interpretations: int = 15,
    global_interpretation_cap: int = 50,
    cooldown_seconds: int = 2,
    quota_path: Path | None = None,
    now: float | None = None,
) -> tuple[bool, str]:
    """Fail-closed atomic check + slot reservation before calling the optional Gemini API."""
    resolved_path = quota_path if quota_path is not None else get_llm_quota_path()
    return _reserve_access_atomic(
        live_enabled=live_enabled,
        has_api_key=has_api_key,
        disabled_msg="Live LLM interpretation is disabled; using offline rule-based interpreter.",
        missing_key_msg="GEMINI_API_KEY is not configured; using offline rule-based interpreter.",
        invite_passcode=invite_passcode,
        entered_passcode=entered_passcode,
        passcode_msg="Enter the invited tester passcode to use live Gemini interpretation.",
        session_count=session_count,
        max_session_count=max_session_interpretations,
        session_limit_msg=(
            f"Session LLM limit reached ({session_count}/{max_session_interpretations}). "
            "Using offline rule-based interpreter."
        ),
        global_cap=global_interpretation_cap,
        global_cap_msg="Shared LLM cap reached ({used}/{cap}). Using offline rule-based interpreter.",
        cooldown_seconds=cooldown_seconds,
        quota_path=resolved_path,
        now=now,
    )


def evaluate_llm_access(
    *,
    live_enabled: bool,
    has_api_key: bool,
    invite_passcode: str | None,
    entered_passcode: str | None,
    session_count: int,
    max_session_interpretations: int = 15,
    global_interpretation_cap: int = 50,
    cooldown_seconds: int = 2,
    quota_path: Path = DEFAULT_LLM_QUOTA_PATH,
    now: float | None = None,
) -> tuple[bool, str]:
    """Return (allowed, reason) before allowing an optional Gemini LLM refinement call."""
    return _check_access_common(
        live_enabled=live_enabled,
        has_api_key=has_api_key,
        disabled_msg="Live LLM interpretation is disabled; using offline rule-based interpreter.",
        missing_key_msg="GEMINI_API_KEY is not configured; using offline rule-based interpreter.",
        invite_passcode=invite_passcode,
        entered_passcode=entered_passcode,
        passcode_msg="Enter the invited tester passcode to use live Gemini interpretation.",
        session_count=session_count,
        max_session_count=max_session_interpretations,
        session_limit_msg=(
            f"Session LLM limit reached ({session_count}/{max_session_interpretations}). "
            "Using offline rule-based interpreter."
        ),
        global_cap=global_interpretation_cap,
        global_cap_msg="Shared LLM cap reached ({used}/{cap}). Using offline rule-based interpreter.",
        cooldown_seconds=cooldown_seconds,
        quota_path=quota_path,
        now=now,
    )
