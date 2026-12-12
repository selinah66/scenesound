"""In-memory sliding-window rate limiters for uploads and page requests."""
from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Mapping
import os
import threading
import time

UPLOAD_LIMIT_PER_MINUTE = 10
PAGE_LIMIT_PER_MINUTE = 100
WINDOW_SECONDS = 60.0


class RateLimitExceeded(RuntimeError):
    """Raised when a user or visitor exceeds a configured rate limit."""


class SlidingWindowLimiter:
    """Thread-safe per-key sliding-window rate limiter."""

    def __init__(self, *, env_var: str, default_limit: int, window_seconds: float = WINDOW_SECONDS):
        self.env_var = env_var
        self.default_limit = default_limit
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def limit(self) -> int:
        raw = os.environ.get(self.env_var)
        if raw is None or not raw.strip():
            return self.default_limit
        try:
            return max(0, int(raw.strip()))
        except ValueError:
            return self.default_limit

    def allow(self, key: str, *, now: float | None = None, limit: int | None = None) -> bool:
        effective = self.limit() if limit is None else limit
        if effective <= 0:
            return True
        clean_key = str(key or "anonymous")[:200]
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        with self._lock:
            bucket = self._events[clean_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= effective:
                return False
            bucket.append(current)
            if len(self._events) > 4096:
                stale = [k for k, q in self._events.items() if not q or q[-1] <= cutoff]
                for stale_key in stale:
                    del self._events[stale_key]
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


upload_limiter = SlidingWindowLimiter(
    env_var="SCENESOUND_UPLOAD_RATE_LIMIT",
    default_limit=UPLOAD_LIMIT_PER_MINUTE,
)
page_limiter = SlidingWindowLimiter(
    env_var="SCENESOUND_PAGE_RATE_LIMIT",
    default_limit=PAGE_LIMIT_PER_MINUTE,
)


def request_visitor_key(headers=None, *, fallback: str = "anonymous") -> str:
    """Return a bounded client identifier from forwarded IP headers or fallback."""
    if isinstance(headers, Mapping):
        for header_name in ("x-forwarded-for", "X-Forwarded-For", "x-real-ip", "X-Real-IP"):
            raw = headers.get(header_name)
            if isinstance(raw, str) and raw.strip():
                first = raw.split(",")[0].strip()
                if first:
                    return f"ip:{first[:128]}"
    return str(fallback or "anonymous")[:200]


def check_upload_rate_limit(owner_id: str, *, now: float | None = None) -> None:
    if not upload_limiter.allow(f"upload:{owner_id}", now=now):
        raise RateLimitExceeded(
            "You have reached the upload limit for now. Please wait a minute and try again."
        )


def check_page_rate_limit(visitor_key: str, *, now: float | None = None) -> None:
    if not page_limiter.allow(f"page:{visitor_key}", now=now):
        raise RateLimitExceeded(
            "Too many requests. Please wait a minute and try again."
        )
