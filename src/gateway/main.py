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

from .auth import Authenticator, Principal
from .cache import SemanticCache
from .config import Settings
from .embeddings import make_embedder
from .providers import (CircuitBreaker, GroqProvider, MockCheapProvider,
                        MockProvider, ProviderChain, ProviderError, _word_chunks,
                        cheap_confidence, estimate_tokens)
from .ratelimit import TokenBucketLimiter
from .telemetry import RequestRecord, Telemetry

class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    client_id: str = "default"

class InvalidateRequest(BaseModel):
    entity_type: str | None = None
    intent: str | None = None
    all: bool = False
    reason: str = ""

class Gateway:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        s = self.settings
        self.cache = SemanticCache(make_embedder(s.embedder), threshold=s.cache_threshold,
                                   max_entries=s.cache_max_entries, ttl_s=s.cache_ttl_s,
                                   entity_guard=s.entity_guard,
                                   intent_partition=s.intent_partition,
                                   store_path=s.cache_db_path)
        self.limiter = TokenBucketLimiter(capacity=s.rate_capacity,
                                          refill_per_s=s.rate_refill_per_s)
        if s.provider == "groq":
            # real primary (Groq via connector), mock fallback keeps the
            # service up when the free tier rate-limits (component 3)
            self.providers = [GroqProvider(model=s.groq_model),
                              MockProvider("mock-secondary", latency_s=0.03)]
        else:
            self.providers = [MockProvider("mock-primary", latency_s=0.02),
                              MockProvider("mock-secondary", latency_s=0.03)]
        self.chain = ProviderChain(self.providers,
                                   CircuitBreaker(s.breaker_fail_threshold, s.breaker_reset_s))
        # Component 5: auth is opt-in (GW_AUTH_ENABLED); when off, both
        # are None and the request path below is byte-for-byte the old
        # behaviour under the single implicit "default" tenant.
        self.auth = Authenticator.from_spec(s.api_keys) if s.auth_enabled else None
        # Per-tenant quota: a SEPARATE token bucket keyed by tenant.
        # The per-client rate limiter bounds one caller's burst rate
        # (fairness); the tenant quota bounds a whole tenant's aggregate
        # consumption across all its clients/keys (budget / plan limit).
        self.quota = (TokenBucketLimiter(capacity=s.tenant_quota_capacity,
                                         refill_per_s=s.tenant_quota_refill_per_s)
                      if s.tenant_quota_capacity else None)
        self.telemetry = Telemetry()
        self._sem = asyncio.Semaphore(s.max_concurrency)
        self._waiting = 0
        self.cheap = MockCheapProvider()
        self.escalations = 0            # cascade: cheap -> expensive (item 4)
        self.verifications = 0         # high-stakes verify-then-serve (item 7)
        self.verification_catches = 0
        self.shed_delay_count = 0       # CoDel-style sheds (item 6)
        import collections as _c
        self._wait_times = _c.deque()   # enqueue times of waiting requests
        self._over_since: float | None = None

    def _cost_of(self, result) -> float:
        if result.provider == self.cheap.name:
            return self.cheap.cost_usd(result)
        if result.provider == self.providers[0].name:
            return self.providers[0].cost_usd(result)
        return self.providers[1].cost_usd(result)

    @staticmethod
    def _needs_verification(entry) -> bool:
        """High-stakes reads (SPEC_V4 §8): PO status always; inventory
        when the cached quantity is large (>= 400 units)."""
        if entry.intent == "po_status":
            return True
        if entry.intent == "inventory":
            import re as _re
            mm = _re.search(r"(\d+) units available", entry.response)
            if mm is None:
                return True   # unparseable cached answer: verify, do not trust
            return int(mm.group(1)) >= 400
        return False

    def _resolve_principal(self, req: ChatRequest, principal: Principal | None):
        """Component 5 admission identity. Returns (tenant_id, client_id)
        or None when auth is enabled and no valid principal was supplied.
        With auth disabled the caller keeps its stated client_id under
        the implicit "default" tenant — the pre-component-5 behaviour."""
        if self.settings.auth_enabled:
            if principal is None:
                return None
            return principal.tenant_id, principal.client_id
        return "default", req.client_id

    async def handle_chat(self, req: ChatRequest,
                          principal: Principal | None = None) -> tuple[int, dict, dict]:
        start = time.perf_counter()
        resolved = self._resolve_principal(req, principal)
        if resolved is None:
            self.telemetry.record(RequestRecord(
                ts=time.time(), client_id=req.client_id, provider=None,
                cache_hit=False, status="unauthorized",
                latency_ms=(time.perf_counter() - start) * 1000))
            return 401, {"error": "unauthorized", "detail": "missing or invalid API key"}, {}
        tenant_id, client_id = resolved
        def done(status, provider=None, cache_hit=False, result=None, cost=0.0):
            self.telemetry.record(RequestRecord(
                ts=time.time(), client_id=client_id, provider=provider,
                cache_hit=cache_hit, status=status,
                latency_ms=(time.perf_counter() - start) * 1000,
                input_tokens=result.input_tokens if result else 0,
                output_tokens=result.output_tokens if result else 0,
                cost_usd=cost, tenant_id=tenant_id))
        # Per-tenant quota is charged at the provider-work points below
        # (cache miss, or a verify-then-serve fetch) — cache hits are
        # FREE (D11 as revised 2026-12-15, user decision). The per-client
        # rate limiter still bounds every request's rate, hits included.
        # 1. rate limit (per client)
        allowed, retry = self.limiter.allow(client_id)
        if not allowed:
            done("rate_limited")
            return 429, {"error": "rate_limited", "retry_after_s": round(retry, 2)}, {"Retry-After": str(max(1, round(retry)))}
        # 2. semantic cache (tenant-isolated)
        hit = self.cache.get(req.prompt, tenant_id=tenant_id)
        if hit is not None:
            if self.settings.verify_high_stakes and self._needs_verification(hit):
                # verify-then-serve: ask the provider anyway; serve the
                # cached answer only if the fresh answer agrees. The
                # verification fetch is provider work: it consumes quota.
                if self.quota is not None:
                    allowed, retry = self.quota.allow(tenant_id)
                    if not allowed:
                        done("tenant_quota_exceeded")
                        return 429, {"error": "tenant_quota_exceeded", "tenant_id": tenant_id,
                                     "retry_after_s": round(retry, 2)}, {"Retry-After": str(max(1, round(retry)))}
                self.verifications += 1
                try:
                    fresh = await self.chain.complete(req.prompt)
                except ProviderError:
                    fresh = None
                if fresh is not None and fresh.text != hit.response:
                    self.verification_catches += 1
                    self.cache.put(req.prompt, fresh.text, fresh.provider, tenant_id=tenant_id)
                    c = self._cost_of(fresh)
                    done("ok", provider=fresh.provider, result=fresh, cost=c)
                    return 200, {"response": fresh.text, "provider": fresh.provider,
                                 "cache_hit": False, "cache_verified": False,
                                 "verification_catch": True, "cost_usd": round(c, 6)}, {}
                c = self._cost_of(fresh) if fresh is not None else 0.0
                done("ok", provider=hit.provider, cache_hit=True,
                     result=fresh, cost=c)
                return 200, {"response": hit.response, "provider": hit.provider,
                             "cache_hit": True, "cache_verified": True,
                             "cost_usd": round(c, 6)}, {}
            done("ok", provider=hit.provider, cache_hit=True)
            return 200, {"response": hit.response, "provider": hit.provider,
                         "cache_hit": True, "cost_usd": 0.0}, {}
        # quota: a miss is provider work — charge it here, after the
        # cache has had its chance to serve the request for free
        if self.quota is not None:
            allowed, retry = self.quota.allow(tenant_id)
            if not allowed:
                done("tenant_quota_exceeded")
                return 429, {"error": "tenant_quota_exceeded", "tenant_id": tenant_id,
                             "retry_after_s": round(retry, 2)}, {"Retry-After": str(max(1, round(retry)))}
        # 3. bounded queue / backpressure (delay policy sheds at dequeue,
        # below, where sojourn time is known — CoDel drops at the head)
        if self._waiting >= self.settings.queue_max_waiting:
            done("backpressure")
            return 503, {"error": "backpressure", "detail": "queue full, retry later"}, {"Retry-After": "1"}
        self._waiting += 1
        my_enqueue = time.perf_counter()
        self._wait_times.append(my_enqueue)
        try:
            async with self._sem:
                if self.settings.shed_policy == "delay":
                    # CoDel-style drop at the head: if MY sojourn time in
                    # the queue already exceeds the target, and breaches
                    # have persisted over the interval, serving me helps
                    # no one — I would complete stale; drop fast instead
                    now = time.perf_counter()
                    sojourn_ms = (now - my_enqueue) * 1000
                    if sojourn_ms > self.settings.shed_target_ms:
                        if self._over_since is None:
                            self._over_since = now
                        elif (now - self._over_since) * 1000 > self.settings.shed_interval_ms:
                            self.shed_delay_count += 1
                            done("shed_delay")
                            return 503, {"error": "shed_delay", "detail": "queueing delay over target, retry later"}, {"Retry-After": "1"}
                    else:
                        self._over_since = None
                if self.settings.cascade_tau is not None:
                    # cascade routing (item 4): cheap tier first, escalate
                    # to the provider chain when its confidence is low
                    cheap_result = await self.cheap.complete(req.prompt)
                    if cheap_confidence(req.prompt) >= self.settings.cascade_tau:
                        result = cheap_result
                        cost = self._cost_of(cheap_result)
                    else:
                        self.escalations += 1
                        result = await self.chain.complete(req.prompt)
                        cost = self._cost_of(cheap_result) + self._cost_of(result)
                else:
                    result = await self.chain.complete(req.prompt)
                    cost = self._cost_of(result)
        except ProviderError as e:
            done("error")
            return 502, {"error": "provider_error", "detail": str(e)}, {}
        finally:
            self._waiting -= 1
            if self._wait_times:
                self._wait_times.popleft()
        # 4. store + respond
        self.cache.put(req.prompt, result.text, result.provider, tenant_id=tenant_id)
        done("ok", provider=result.provider, result=result, cost=cost)
        return 200, {"response": result.text, "provider": result.provider,
                     "cache_hit": False, "cost_usd": round(cost, 6),
                     "latency_ms": round(result.latency_ms, 2)}, {}

    async def handle_chat_stream(self, req: ChatRequest,
                                 principal: Principal | None = None):
        """Streaming twin of handle_chat (component 4). Yields event
        dicts: token / done / error. Cache semantics, decided in the
        ROADMAP before building: a hit streams the cached answer in
        chunks; a miss streams provider tokens and caches ONLY the
        completed response — a mid-stream failure caches nothing.
        High-stakes hits keep verify-then-serve (verified first, then
        streamed). Cascade routing does not apply on this path yet."""
        start = time.perf_counter()
        resolved = self._resolve_principal(req, principal)
        if resolved is None:
            self.telemetry.record(RequestRecord(
                ts=time.time(), client_id=req.client_id, provider=None,
                cache_hit=False, status="unauthorized",
                latency_ms=(time.perf_counter() - start) * 1000))
            yield {"event": "error", "error": "unauthorized"}
            return
        tenant_id, client_id = resolved
        def record(status, provider=None, cache_hit=False, text="", ttft=None, cost=0.0):
            self.telemetry.record(RequestRecord(
                ts=time.time(), client_id=client_id, provider=provider,
                cache_hit=cache_hit, status=status,
                latency_ms=(time.perf_counter() - start) * 1000,
                input_tokens=estimate_tokens(req.prompt),
                output_tokens=estimate_tokens(text) if text else 0,
                cost_usd=cost, ttft_ms=ttft, tenant_id=tenant_id))
        allowed, retry = self.limiter.allow(client_id)
        if not allowed:
            record("rate_limited")
            yield {"event": "error", "error": "rate_limited", "retry_after_s": round(retry, 2)}
            return
        hit = self.cache.get(req.prompt, tenant_id=tenant_id)
        if hit is not None:
            text = hit.response
            if self.settings.verify_high_stakes and self._needs_verification(hit):
                # the verification fetch is provider work: it consumes quota
                if self.quota is not None:
                    allowed, retry = self.quota.allow(tenant_id)
                    if not allowed:
                        record("tenant_quota_exceeded")
                        yield {"event": "error", "error": "tenant_quota_exceeded",
                               "retry_after_s": round(retry, 2)}
                        return
                self.verifications += 1
                try:
                    fresh = await self.chain.complete(req.prompt)
                except ProviderError:
                    fresh = None
                if fresh is not None and fresh.text != hit.response:
                    self.verification_catches += 1
                    self.cache.put(req.prompt, fresh.text, fresh.provider, tenant_id=tenant_id)
                    text = fresh.text
            ttft = None
            for part in _word_chunks(text):
                if ttft is None:
                    ttft = (time.perf_counter() - start) * 1000
                yield {"event": "token", "text": part}
            record("ok", provider=hit.provider, cache_hit=True, text=text, ttft=ttft)
            yield {"event": "done", "provider": hit.provider, "cache_hit": True,
                   "ttft_ms": round(ttft or 0.0, 2),
                   "latency_ms": round((time.perf_counter() - start) * 1000, 2)}
            return
        # quota: a miss is provider work — charge after the cache's
        # chance to serve it free (D11 revised); hits never reach here
        if self.quota is not None:
            allowed, retry = self.quota.allow(tenant_id)
            if not allowed:
                record("tenant_quota_exceeded")
                yield {"event": "error", "error": "tenant_quota_exceeded",
                       "retry_after_s": round(retry, 2)}
                return
        if self._waiting >= self.settings.queue_max_waiting:
            record("backpressure")
            yield {"event": "error", "error": "backpressure"}
            return
        self._waiting += 1
        parts: list[str] = []
        ttft = None
        try:
            async with self._sem:
                async for chunk in self.chain.stream(req.prompt):
                    if ttft is None:
                        ttft = (time.perf_counter() - start) * 1000
                    parts.append(chunk)
                    yield {"event": "token", "text": chunk}
        except ProviderError as e:
            record("error", provider=self.chain.last_stream_provider)
            yield {"event": "error", "error": "provider_error", "detail": str(e),
                   "partial_tokens": len(parts)}
            return
        finally:
            self._waiting -= 1
        text = "".join(parts)
        provider = self.chain.last_stream_provider
        self.cache.put(req.prompt, text, provider, tenant_id=tenant_id)
        record("ok", provider=provider, text=text, ttft=ttft)
        yield {"event": "done", "provider": provider, "cache_hit": False,
               "ttft_ms": round(ttft or 0.0, 2),
               "latency_ms": round((time.perf_counter() - start) * 1000, 2)}

def create_app(gateway: Gateway | None = None) -> FastAPI:
    gw = gateway or Gateway()
    app = FastAPI(title="LLM Gateway / Agent Runtime", version="0.1.0")
    app.state.gateway = gw

    def _principal(request: Request) -> Principal | None:
        """Authenticate the X-API-Key header. None when auth is disabled
        (routes then skip every check) or when the key is missing/invalid
        (routes then 401)."""
        if gw.auth is None:
            return None
        return gw.auth.authenticate(request.headers.get("x-api-key"))

    def _forbidden(principal: Principal, endpoint: str) -> JSONResponse:
        return JSONResponse(status_code=403, content={
            "error": "forbidden",
            "detail": f"role '{principal.role}' may not access {endpoint}"})

    @app.get("/health")
    async def health():
        # liveness probe: deliberately unauthenticated, carries no tenant data
        return {"status": "ok", "providers": [p.name for p in gw.providers]}

    @app.post("/v1/chat")
    async def chat(req: ChatRequest, request: Request):
        principal = _principal(request)
        if gw.auth is None and req.client_id == "default":
            # legacy (auth off): an X-API-Key header doubles as client_id
            key = request.headers.get("x-api-key")
            if key:
                req.client_id = key
        status, body, headers = await gw.handle_chat(req, principal)
        return JSONResponse(status_code=status, content=body, headers=headers)

    @app.post("/v1/cache/invalidate")
    async def invalidate(req: InvalidateRequest, request: Request):
        tenant_scope = None  # None = all tenants (auth off, or admin)
        if gw.auth is not None:
            principal = _principal(request)
            if principal is None:
                return JSONResponse(status_code=401, content={
                    "error": "unauthorized", "detail": "missing or invalid API key"})
            if not principal.allows("invalidate"):
                return _forbidden(principal, "invalidate")
            if principal.role != "admin":
                # operators invalidate only their own tenant's entries
                tenant_scope = principal.tenant_id
        n = gw.cache.invalidate(entity_type=req.entity_type, intent=req.intent,
                                all_entries=req.all, tenant_id=tenant_scope)
        return {"invalidated": n, "reason": req.reason, "entries_remaining": len(gw.cache._store)}

    @app.post("/v1/chat/stream")
    async def chat_stream(req: ChatRequest, request: Request):
        principal = _principal(request)
        if gw.auth is None and req.client_id == "default":
            key = request.headers.get("x-api-key")
            if key:
                req = ChatRequest(prompt=req.prompt, client_id=key)
        import json as _json
        from fastapi.responses import StreamingResponse
        async def sse():
            async for ev in gw.handle_chat_stream(req, principal):
                event = ev.pop("event")
                yield f"event: {event}\ndata: {_json.dumps(ev)}\n\n"
        return StreamingResponse(sse(), media_type="text/event-stream")

    @app.get("/metrics")
    async def metrics(request: Request):
        if gw.auth is not None:
            principal = _principal(request)
            if principal is None:
                return JSONResponse(status_code=401, content={
                    "error": "unauthorized", "detail": "missing or invalid API key"})
            if not principal.allows("metrics"):
                return _forbidden(principal, "metrics")
        m = gw.telemetry.summary()
        m["auth_enabled"] = gw.auth is not None
        m["tenant_quota_rejected"] = gw.quota.rejected if gw.quota is not None else 0
        m["cache"] = gw.cache.stats()
        m["fallbacks"] = gw.chain.fallbacks
        m["rate_limiter_rejected"] = gw.limiter.rejected
        m["queue_waiting"] = gw._waiting
        m["cascade_escalations"] = gw.escalations
        m["verifications"] = gw.verifications
        m["verification_catches"] = gw.verification_catches
        m["shed_delay"] = gw.shed_delay_count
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
