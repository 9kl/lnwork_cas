# -*- coding: utf-8 -*-
"""Thread-safe in-memory sliding-window rate limiter for IP + route protection."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Tuple


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int
    reset_after: int

    def headers(self) -> Dict[str, str]:
        hdrs = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
            "X-RateLimit-Reset": str(max(0, self.reset_after)),
        }
        if not self.allowed:
            hdrs["Retry-After"] = str(max(1, self.retry_after))
        return hdrs


class SlidingWindowRateLimiter:
    """Memory-bounded sliding-window rate limiter keyed by (scope, subject)."""

    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._max_keys = max(100, int(max_keys))
        self._lock = threading.Lock()
        self._buckets: Dict[Tuple[str, str], Deque[float]] = {}

    def check(
        self,
        scope: str,
        subject: str,
        *,
        limit: int,
        window_seconds: int = 60,
        now: float | None = None,
    ) -> RateLimitDecision:
        if limit <= 0:
            return RateLimitDecision(allowed=True, limit=0, remaining=0, retry_after=0, reset_after=0)

        ts = time.monotonic() if now is None else float(now)
        window = max(1, int(window_seconds))
        cutoff = ts - window
        key = (scope, subject or "unknown")

        with self._lock:
            if len(self._buckets) >= self._max_keys and key not in self._buckets:
                self._evict_stale(cutoff)
                if len(self._buckets) >= self._max_keys:
                    # Drop oldest inserted key as safety cap against key-flooding OOM
                    oldest_key = next(iter(self._buckets))
                    self._buckets.pop(oldest_key, None)

            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq

            while dq and dq[0] <= cutoff:
                dq.popleft()

            count = len(dq)
            if count >= limit:
                oldest = dq[0]
                retry_after = max(1, int(math.ceil((oldest + window) - ts)))
                return RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    retry_after=retry_after,
                    reset_after=retry_after,
                )

            dq.append(ts)
            remaining = limit - len(dq)
            reset_after = max(1, int(math.ceil((dq[0] + window) - ts)))
            return RateLimitDecision(
                allowed=True,
                limit=limit,
                remaining=remaining,
                retry_after=0,
                reset_after=reset_after,
            )

    def _evict_stale(self, cutoff: float) -> None:
        stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
        for k in stale:
            self._buckets.pop(k, None)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


# Process-wide shared rate limiter instance
rate_limiter = SlidingWindowRateLimiter()
