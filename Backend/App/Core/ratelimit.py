"""Rate limiting for unauthenticated / abuse-prone endpoints.

A tiny interface with an in-process fixed-window implementation. It is
deliberately swappable: a Redis-backed limiter can replace ``InMemoryRateLimiter``
behind the same ``RateLimiter`` interface for multi-process deployments, without
touching call sites.

Per-account login lockout is handled separately in the DB (``users.locked_until``
/ ``failed_login_count``) so it survives restarts; this limiter guards per-IP /
per-identifier bursts on login, forgot-password, and MFA endpoints.
"""
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict


class RateLimiter:
    """Interface: return True if the action is allowed and record the hit."""

    def allow(self, key: str) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def reset(self, key: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class InMemoryRateLimiter(RateLimiter):
    """Fixed sliding window, process-local. Thread-safe for the dev/test server."""

    def __init__(self, max_hits: int, window_seconds: int):
        self._max = max_hits
        self._window = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self._max:
                return False
            q.append(now)
            return True

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


def lockout_delay(failure_count: int, base_seconds: int, max_seconds: int) -> int:
    """Exponential backoff for repeated login failures (used for locked_until)."""
    if failure_count <= 0:
        return 0
    delay = base_seconds * (2 ** (failure_count - 1))
    return min(delay, max_seconds)
