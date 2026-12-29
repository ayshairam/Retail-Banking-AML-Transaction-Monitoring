"""Small in-process sliding-window rate limiter for authentication endpoints.

For multi-instance deployments put a shared limiter (e.g. at the load balancer / API gateway)
in front; this protects a single EC2 instance from brute-force attempts.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.exceptions import RateLimitError

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def check(key: str, limit: int, window_seconds: int = 60) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            raise RateLimitError("Too many requests. Please wait a minute and try again.")
        q.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
