"""
In-process rate limiting for /query, keyed by user id or client IP.

Each key has two sliding windows (per minute and per day). State lives in
this process, which matches the single-worker uvicorn deployment; running
several workers would need a shared store such as Redis.
"""
import os
import time
from collections import deque
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class Limits:
    per_minute: int
    per_day: int


@dataclass(frozen=True)
class Decision:
    allowed: bool
    retry_after_s: int = 0


def limits_from_env(prefix: str, per_minute: int, per_day: int) -> Limits:
    return Limits(
        per_minute=int(os.getenv(f"{prefix}_PER_MINUTE", per_minute)),
        per_day=int(os.getenv(f"{prefix}_PER_DAY", per_day)),
    )


class RateLimiter:
    _MINUTE = 60.0
    _DAY = 86400.0

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str, limits: Limits) -> Decision:
        """Record a hit for key if it fits within limits; otherwise say how long to wait."""
        now = self._clock()

        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self._DAY:
                hits.popleft()

            minute_hits = [t for t in hits if now - t < self._MINUTE]
            if len(minute_hits) >= limits.per_minute:
                return Decision(allowed=False, retry_after_s=int(self._MINUTE - (now - minute_hits[0])) + 1)

            if len(hits) >= limits.per_day:
                return Decision(allowed=False, retry_after_s=int(self._DAY - (now - hits[0])) + 1)

            hits.append(now)
            return Decision(allowed=True)
