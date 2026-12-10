"""Per-client token bucket rate limiter.

Token bucket (DDIA ch.11 stream/batching intuition applied to admission
control): allows short bursts up to capacity while bounding sustained rate.
Per-client buckets keep one noisy agent from starving the others.
"""
from __future__ import annotations
import time
from dataclasses import dataclass, field

@dataclass
class _Bucket:
    tokens: float
    updated: float = field(default_factory=time.monotonic)

class TokenBucketLimiter:
    def __init__(self, capacity: int = 20, refill_per_s: float = 5.0):
        self.capacity = float(capacity)
        self.refill = refill_per_s
        self._buckets: dict[str, _Bucket] = {}
        self.rejected = 0

    def allow(self, client_id: str) -> tuple[bool, float]:
        now = time.monotonic()
        b = self._buckets.setdefault(client_id, _Bucket(tokens=self.capacity))
        b.tokens = min(self.capacity, b.tokens + (now - b.updated) * self.refill)
        b.updated = now
        if b.tokens >= 1.0:
            b.tokens -= 1.0
            return True, 0.0
        self.rejected += 1
        retry_after = (1.0 - b.tokens) / self.refill if self.refill else 1.0
        return False, retry_after
