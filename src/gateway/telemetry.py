"""Per-request telemetry + aggregate metrics.

Every request records latency, provider, cache outcome, token counts and
estimated cost (Huyen, Designing ML Systems ch.6/7 — you cannot operate what
you do not measure at inference time). Aggregates expose p50/p95/p99 so the
load-test numbers in BENCH.md come from the service itself, not the client.
"""
from __future__ import annotations
import time
from collections import deque
from dataclasses import dataclass

@dataclass
class RequestRecord:
    ts: float
    client_id: str
    provider: str | None
    cache_hit: bool
    status: str            # ok | rate_limited | backpressure | error
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    ttft_ms: float | None = None   # streaming only (component 4)
    cost_usd: float = 0.0
    tenant_id: str = "default"     # component 5: isolation/accounting boundary

class Telemetry:
    def __init__(self, max_records: int = 10000):
        self.records: deque[RequestRecord] = deque(maxlen=max_records)

    def record(self, rec: RequestRecord) -> None:
        self.records.append(rec)

    @staticmethod
    def _pct(values: list[float], p: float) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        idx = min(len(s) - 1, int(round((p / 100) * (len(s) - 1))))
        return round(s[idx], 2)

    def summary(self) -> dict:
        recs = list(self.records)
        ok = [r for r in recs if r.status == "ok"]
        lat = [r.latency_ms for r in ok]
        ttfts = [r.ttft_ms for r in ok if r.ttft_ms is not None]
        return {
            "ttft_p50_ms": round(Telemetry._pct(ttfts, 50), 2) if ttfts else None,
            "requests_total": len(recs),
            "requests_ok": len(ok),
            "errors": sum(1 for r in recs if r.status == "error"),
            "rate_limited": sum(1 for r in recs if r.status == "rate_limited"),
            "backpressure_rejected": sum(1 for r in recs if r.status == "backpressure"),
            "cache_hits": sum(1 for r in ok if r.cache_hit),
            "latency_ms": {"p50": self._pct(lat, 50), "p95": self._pct(lat, 95),
                           "p99": self._pct(lat, 99)},
            "tokens_in": sum(r.input_tokens for r in ok),
            "tokens_out": sum(r.output_tokens for r in ok),
            "cost_usd_total": round(sum(r.cost_usd for r in ok), 6),
            "tenant_quota_rejected": sum(1 for r in recs if r.status == "tenant_quota_exceeded"),
            "unauthorized": sum(1 for r in recs if r.status == "unauthorized"),
            "by_tenant": {t: sum(1 for r in ok if r.tenant_id == t)
                          for t in {r.tenant_id for r in recs}},
        }
