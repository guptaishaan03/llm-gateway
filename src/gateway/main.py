"""LLM gateway / agent runtime — FastAPI service.

Request path: rate limit -> semantic cache -> bounded queue (backpressure)
-> provider chain (fallback + circuit breaker) -> cache store -> telemetry.

Backpressure (DDIA ch.11 — bounded queues beat unbounded ones: an unbounded
queue converts overload into memory growth and unbounded latency; a bounded
queue converts it into fast, honest 503s the caller can retry):
requests wait only up to queue_max_waiting; beyond that they are rejected
immediately with 503 + Retry-After instead of queueing forever.
"""
from __future__ import annotations
import asyncio, time
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .cache import SemanticCache
from .config import Settings
from .embeddings import HashingEmbedder
from .providers import CircuitBreaker, MockProvider, ProviderChain, ProviderError
from .ratelimit import TokenBucketLimiter
from .telemetry import RequestRecord, Telemetry

class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    client_id: str = "default"

class InvalidateRequest(BaseModel):
    entity_type: str | None = None
    all: bool = False
    reason: str = ""

class Gateway:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        s = self.settings
        self.cache = SemanticCache(HashingEmbedder(), threshold=s.cache_threshold,
                                   max_entries=s.cache_max_entries, ttl_s=s.cache_ttl_s,
                                   entity_guard=s.entity_guard,
                                   intent_partition=s.intent_partition)
        self.limiter = TokenBucketLimiter(capacity=s.rate_capacity,
                                          refill_per_s=s.rate_refill_per_s)
        self.providers = [MockProvider("mock-primary", latency_s=0.02),
                          MockProvider("mock-secondary", latency_s=0.03)]
        self.chain = ProviderChain(self.providers,
                                   CircuitBreaker(s.breaker_fail_threshold, s.breaker_reset_s))
        self.telemetry = Telemetry()
        self._sem = asyncio.Semaphore(s.max_concurrency)
        self._waiting = 0

    async def handle_chat(self, req: ChatRequest) -> tuple[int, dict, dict]:
        start = time.perf_counter()
        def done(status, provider=None, cache_hit=False, result=None, cost=0.0):
            self.telemetry.record(RequestRecord(
                ts=time.time(), client_id=req.client_id, provider=provider,
                cache_hit=cache_hit, status=status,
                latency_ms=(time.perf_counter() - start) * 1000,
                input_tokens=result.input_tokens if result else 0,
                output_tokens=result.output_tokens if result else 0,
                cost_usd=cost))
        # 1. rate limit
        allowed, retry = self.limiter.allow(req.client_id)
        if not allowed:
            done("rate_limited")
            return 429, {"error": "rate_limited", "retry_after_s": round(retry, 2)}, {"Retry-After": str(max(1, round(retry)))}
        # 2. semantic cache
        hit = self.cache.get(req.prompt)
        if hit is not None:
            done("ok", provider=hit.provider, cache_hit=True)
            return 200, {"response": hit.response, "provider": hit.provider,
                         "cache_hit": True, "cost_usd": 0.0}, {}
        # 3. bounded queue / backpressure
        if self._waiting >= self.settings.queue_max_waiting:
            done("backpressure")
            return 503, {"error": "backpressure", "detail": "queue full, retry later"}, {"Retry-After": "1"}
        self._waiting += 1
        try:
            async with self._sem:
                result = await self.chain.complete(req.prompt)
        except ProviderError as e:
            done("error")
            return 502, {"error": "provider_error", "detail": str(e)}, {}
        finally:
            self._waiting -= 1
        # 4. store + respond
        cost = self.providers[0].cost_usd(result) if result.provider == self.providers[0].name \
            else self.providers[1].cost_usd(result)
        self.cache.put(req.prompt, result.text, result.provider)
        done("ok", provider=result.provider, result=result, cost=cost)
        return 200, {"response": result.text, "provider": result.provider,
                     "cache_hit": False, "cost_usd": round(cost, 6),
                     "latency_ms": round(result.latency_ms, 2)}, {}

def create_app(gateway: Gateway | None = None) -> FastAPI:
    gw = gateway or Gateway()
    app = FastAPI(title="LLM Gateway / Agent Runtime", version="0.1.0")
    app.state.gateway = gw

    @app.get("/health")
    async def health():
        return {"status": "ok", "providers": [p.name for p in gw.providers]}

    @app.post("/v1/chat")
    async def chat(req: ChatRequest, request: Request):
        if req.client_id == "default":
            key = request.headers.get("x-api-key")
            if key:
                req.client_id = key
        status, body, headers = await gw.handle_chat(req)
        return JSONResponse(status_code=status, content=body, headers=headers)

    @app.post("/v1/cache/invalidate")
    async def invalidate(req: InvalidateRequest):
        n = gw.cache.invalidate(entity_type=req.entity_type, all_entries=req.all)
        return {"invalidated": n, "reason": req.reason, "entries_remaining": len(gw.cache._store)}

    @app.get("/metrics")
    async def metrics():
        m = gw.telemetry.summary()
        m["cache"] = gw.cache.stats()
        m["fallbacks"] = gw.chain.fallbacks
        m["rate_limiter_rejected"] = gw.limiter.rejected
        m["queue_waiting"] = gw._waiting
        m["providers"] = {p.name: {"calls": p.calls, "failures": p.failures,
                                   "breaker_open": gw.chain.breaker.is_open(p.name)}
                          for p in gw.providers}
        return m

    return app

app = create_app()

def run() -> None:
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    run()
