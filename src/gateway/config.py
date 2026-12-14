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
    queue_max_waiting: int = int(os.getenv("GW_QUEUE_MAX", "1000"))  # memory backstop; delay shedding is the operative limit (SPEC_V4 §7)
    max_concurrency: int = int(os.getenv("GW_MAX_CONCURRENCY", "8"))
    embedder: str = os.getenv("GW_EMBEDDER", "hashing")   # hashing | transformer (D3)
    provider: str = os.getenv("GW_PROVIDER", "mock")   # mock | groq (component 3)
    groq_model: str = os.getenv("GW_GROQ_MODEL", "openai/gpt-oss-120b")
    cache_db_path: str | None = os.getenv("GW_CACHE_DB") or None   # SQLite persistence (component 2)
    cascade_tau: float | None = (float(os.environ["GW_CASCADE_TAU"]) if "GW_CASCADE_TAU" in os.environ else None)
    verify_high_stakes: bool = os.getenv("GW_VERIFY_HS", "1") != "0"
    shed_policy: str = os.getenv("GW_SHED_POLICY", "delay")   # depth | delay — delay won the SPEC_V4 A/B (64 vs 32 served-in-SLO)
    shed_target_ms: float = float(os.getenv("GW_SHED_TARGET_MS", "200"))
    shed_interval_ms: float = float(os.getenv("GW_SHED_INTERVAL_MS", "100"))
    entity_guard: bool = os.getenv("GW_ENTITY_GUARD", "1") != "0"
    intent_partition: bool = os.getenv("GW_INTENT_PARTITION", "0") == "1"
    breaker_fail_threshold: int = int(os.getenv("GW_BREAKER_FAILS", "3"))
    breaker_reset_s: float = float(os.getenv("GW_BREAKER_RESET", "30"))
    # Component 5 — auth + tenant quotas + RBAC. Opt-in like
    # GW_EMBEDDER=transformer / GW_PROVIDER=groq: with GW_AUTH_ENABLED
    # unset the gateway behaves exactly as before (no key required,
    # single implicit "default" tenant).
    auth_enabled: bool = os.getenv("GW_AUTH_ENABLED", "0") == "1"
    api_keys: str = os.getenv("GW_API_KEYS", "")   # key:tenant:role[:client_id], comma-separated (see gateway/auth.py)
    # Per-tenant quota: aggregate token bucket per tenant, enforced only
    # when a capacity is configured. Distinct from the per-client rate
    # limit above — see ARCHITECTURE.md D11.
    tenant_quota_capacity: int | None = (int(os.environ["GW_TENANT_QUOTA_CAPACITY"]) if "GW_TENANT_QUOTA_CAPACITY" in os.environ else None)
    tenant_quota_refill_per_s: float = float(os.getenv("GW_TENANT_QUOTA_REFILL", "5.0"))
