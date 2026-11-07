"""In-memory rate limiting (Phase 8).

Two limiters, both per client IP, both process-local (single-user
app, one backend process — no shared store is needed):

- :class:`LoginLimiter`: counts FAILED login attempts only. After
  ``max_failures`` failures inside ``window_seconds`` the IP is
  locked out until the oldest failure ages out. A successful login
  clears the counter. This is what stops password guessing.
- :class:`ApiLimiter`: a sliding-window counter for general API
  traffic (default 600 requests/min/IP). Liveness probes
  (``/system/health``, ``/system/version``) and CORS preflights are
  exempt — they must keep working even under load.

Both are deliberately simple: no dependency, no persistence (a
restart resets counters — acceptable for a local app, and a restart
does not weaken the login lockout in practice because guessing
needs thousands of attempts, not a handful across restarts).

Rate-limit state lives on ``app.state`` (created in
``app.main.create_app`` from env), so tests get a fresh limiter per
app instance.
"""

from __future__ import annotations

import time
from collections import deque


class LoginLimiter:
    """Failed-login lockout: N failures in a window → 429."""

    def __init__(self, max_failures: int = 5, window_seconds: int = 900):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}

    def _prune(self, key: str, now: float) -> deque[float]:
        events = self._failures.setdefault(key, deque())
        while events and now - events[0] > self.window_seconds:
            events.popleft()
        return events

    def record_failure(self, key: str) -> None:
        self._prune(key, time.monotonic()).append(time.monotonic())

    def record_success(self, key: str) -> None:
        self._failures.pop(key, None)

    def is_locked_out(self, key: str) -> bool:
        return len(self._prune(key, time.monotonic())) >= self.max_failures

    def retry_after_seconds(self, key: str) -> int:
        """Seconds until the oldest failure ages out (0 if not locked)."""
        events = self._prune(key, time.monotonic())
        if len(events) < self.max_failures:
            return 0
        remaining = self.window_seconds - (time.monotonic() - events[0])
        return max(1, int(remaining) + 1)


class ApiLimiter:
    """Sliding-window request counter (general API traffic)."""

    def __init__(self, limit_per_minute: int = 600):
        self.limit_per_minute = limit_per_minute
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        """True if the request may proceed (and count it)."""
        if self.limit_per_minute <= 0:
            return True
        now = time.monotonic()
        events = self._hits.setdefault(key, deque())
        while events and now - events[0] > 60:
            events.popleft()
        if len(events) >= self.limit_per_minute:
            return False
        events.append(now)
        return True

    def retry_after_seconds(self) -> int:
        return 60
