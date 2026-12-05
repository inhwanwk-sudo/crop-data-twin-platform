"""In-process sliding-window request limiter for ``POST /auth/login`` (ADR-0081 #6: 20 per minute per IP).

Storage is process memory: ADR-0081 does not name a store, MVP runs a single API process (architecture design
section on deployment), and a restart only resets the counters. A multi-process deployment would need a shared
store (decision to be registered first). See RESULT-WO-003 section 5.
"""
from __future__ import annotations

import threading
from collections import deque
from datetime import datetime

LOGIN_LIMIT = 20
LOGIN_WINDOW_SECONDS = 60
_MAX_KEYS = 10_000


class SlidingWindowLimiter:
    def __init__(self, limit: int = LOGIN_LIMIT, window_seconds: int = LOGIN_WINDOW_SECONDS) -> None:
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: datetime) -> bool:
        """Record one attempt for *key*; False when more than ``limit`` attempts fall in the last window."""
        t = now.timestamp()
        with self._lock:
            dq = self._hits.setdefault(key, deque())
            while dq and dq[0] <= t - self._window:
                dq.popleft()
            if len(dq) >= self._limit:
                return False
            dq.append(t)
            if len(self._hits) > _MAX_KEYS:  # drop idle keys so memory stays bounded
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= t - self._window]:
                    del self._hits[k]
            return True
