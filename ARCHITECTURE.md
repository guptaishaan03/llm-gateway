# Architecture — LLM Gateway / Agent Runtime

## What this is
A production-shaped service that sits between agents/apps and LLM providers:
it admits, caches, queues, routes, and measures every call. Built to put
measured, interview-defensible evidence under four market tags at once:
AI, Systems, APIs, and Evaluation.

## Request path
```
client -> rate limit (token bucket, per client)
       -> semantic cache (cosine over embeddings, threshold + TTL + LRU)
       -> bounded queue (semaphore; full = fast 503 + Retry-After)
       -> provider chain (fallback, per-provider circuit breaker)
       -> cache store -> telemetry (latency, tokens, cost, outcome)
```

## Alternatives considered (researcher pass, 12 options)
Per the standing innovation rule, 12 execution approaches were considered
before building; the bench, not preference, picked the shape:

| # | Approach | Verdict |
|---|----------|---------|
| 1 | Thin proxy, no cache/queue | Rejected — closes none of the systems gap |
| 2 | Exact-match cache only | Rejected — agent traffic paraphrases; hit rate too low |
| 3 | **Semantic cache (embedding cosine)** | **Chosen — highest hit-rate per unit complexity** |
| 4 | Redis-backed cache/queue | Deferred — right at scale, but in-memory v1 keeps the bench reproducible with zero infra; interfaces allow the swap |
| 5 | Kafka-based async queue | Rejected for v1 — turns a sync API into a polling problem; word-only-flag risk in reverse (complexity without need) |
| 6 | Unbounded asyncio queue | Rejected — DDIA: unbounded queues convert overload into latency/memory failure |
| 7 | **Bounded queue + 503 backpressure** | **Chosen** |
| 8 | Fixed-window rate limit | Rejected — bursty agent traffic needs token-bucket burst tolerance |
| 9 | **Token-bucket rate limit, per client** | **Chosen** |
| 10 | Retry-storm fallback (retry same provider N times) | Rejected — amplifies an outage |
| 11 | **Provider fallback + circuit breaker** | **Chosen** |
| 12 | Full transformer embeddings in v1 | Deferred — HashingEmbedder ships behind the Embedder interface; transformer swap is gated on a bench showing hit-rate/false-hit improvement (see D3) |

## Decision log (two-book rule)
Every load-bearing decision cites its governing source, per the rule set on
2026-12-02 (Kleppmann for data/systems, Huyen for the system around the model).

- **D1 — Bounded queue with fast rejection.** Kleppmann, *DDIA* ch.11
  (stream processing / load shedding intuition) + ch.8 (partial failure):
  overload must surface as a fast, retryable 503, not silent queueing.
- **D2 — Semantic over exact caching.** Huyen, *Designing ML Systems* ch.6
  (inference optimisation & caching): cache at the level of meaning, bound
  the risk with a similarity threshold and TTL.
- **D3 — Embedder behind an interface.** Huyen ch.4/6: model components are
  replaceable parts; the v1 hashing embedder is a measured stand-in, and a
  transformer embedder must beat it on the eval bench (hit rate vs false-hit
  rate) before it replaces it. No unverified claims.
  *Outcome (2026-12-12): the transformer embedder (MiniLM-L6-v2) is built
  behind the interface and benched (BENCH.md, component build 1): it cuts
  the unguarded negative-hit rate 83.25% -> 59.25% but does not remove the
  need for the guard, and guarded NH stays 0 on both embedders. Verdict:
  hashing remains the default (deterministic, CI-fast); transformer is the
  documented production option via GW_EMBEDDER. The gate did its job —
  the swap was measured before it was believed.*
- **D4 — Circuit breaker per provider.** Kleppmann, *DDIA* ch.8: in a
  distributed system, assume partial failure; stop paying timeout costs to
  a dead dependency.
- **D5 — Telemetry as a first-class output.** Huyen ch.7 (monitoring):
  per-request latency/token/cost records, aggregated to p50/p95/p99 by the
  service itself, are what make the load numbers in BENCH.md auditable.
- **D6 — Eval gate in CI.** Huyen ch.7 (offline evaluation): the golden set
  is a regression gate; a change that breaks it fails the build.
- **D7 — Mock providers for the bench.** Deterministic providers make load
  and eval numbers reproducible with no keys and no spend. Real providers
  slot behind the same Provider interface. Honest limit: mock latency is
  simulated, so BENCH.md numbers measure the gateway, not a real LLM API.

## Failure log (kept, not hidden)
- v1 backpressure test exposed a design subtlety: with `queue_max_waiting=0`
  a request arriving at a *free* semaphore still proceeds — waiting-room
  semantics only reject when work is actually queued. Documented in the test.
- Semantic cache false-hit risk is real below threshold ~0.8 on short
  prompts; default threshold is 0.82 and is a config knob, not a constant.

## Known limits / next
- In-memory state (cache, buckets, breakers) is per-process: horizontal
  scaling needs the Redis swap noted in option 4.
- No auth beyond a client-id header; no streaming yet; no real provider
  adapter yet. Each is a scoped next step, in that order.

## Failure log — additions from the first bench (2026-12-09)
- Load-test client initially crashed on this machine's `no_proxy` env
  (httpx parses bracketed IPv6 entries badly); fixed by constructing the
  client with `trust_env=False` — a load tool must not inherit proxy env.
- Overload run confirmed the queue is the first saturation point by design
  (41 fast 503s, 0 provider errors at concurrency 60). See BENCH.md.
