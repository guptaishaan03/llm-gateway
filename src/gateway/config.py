from __future__ import annotations
import os
from dataclasses import dataclass

@dataclass
class Settings:
    cache_threshold: float = float(os.getenv("GW_CACHE_THRESHOLD", "0.82"))
    cache_max_entries: int = int(os.getenv("GW_CACHE_MAX", "512"))
    cache_ttl_s: float = float(os.getenv("GW_CACHE_TTL", "3600"))
    rate_capacity: int = int(os.getenv("GW_RATE_CAPACITY", "20"))
    rate_refill_per_s: float = float(os.getenv("GW_RATE_REFILL", "5.0"))
    queue_max_waiting: int = int(os.getenv("GW_QUEUE_MAX", "32"))
    max_concurrency: int = int(os.getenv("GW_MAX_CONCURRENCY", "8"))
    entity_guard: bool = os.getenv("GW_ENTITY_GUARD", "1") != "0"
    intent_partition: bool = os.getenv("GW_INTENT_PARTITION", "0") == "1"
    breaker_fail_threshold: int = int(os.getenv("GW_BREAKER_FAILS", "3"))
    breaker_reset_s: float = float(os.getenv("GW_BREAKER_RESET", "30"))
