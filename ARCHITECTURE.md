# Architecture — LLM Gateway / Agent Runtime

## What this is
A production-shaped service that sits between agents/apps and LLM providers:
it admits, caches, queues, routes, and measures every call. Built to put
measured, interview-defensible evidence under four market tags at once:
AI, Systems, APIs, and Evaluation.

## Request path
```
client -> [auth: API key -> tenant + role]        (component 5, opt-in)
       -> [tenant quota (token bucket, per tenant)] (component 5, opt-in)
       -> rate limit (token bucket, per client)
       -> semantic cache (cosine over embeddings, threshold + TTL + LRU,
          partitioned by tenant)
       -> bounded queue (semaphore; full = fast 503 + Retry-After)
       -> provider chain (fallback, per-provider circuit breaker)
       -> cache store -> telemetry (latency, tokens, cost, outcome)
```
Bracketed stages engage only when configured (`GW_AUTH_ENABLED=1`,
`GW_TENANT_QUOTA_CAPACITY`); unconfigured, the path is the original one.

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
- **D8 — Auth opt-in, default off (component 5).** Huyen ch.7 (operations):
  a serving system is not production-shaped without access control and
  per-consumer accounting — but flipping auth on by default would break
  every existing bench, test and OpsGraph caller. So, like the
  transformer embedder (D3) and the Groq provider, it is selected by env
  (`GW_AUTH_ENABLED=1` + `GW_API_KEYS`); unconfigured, behaviour is
  unchanged and the full pre-existing suite passes untouched.
- **D9 — API keys hashed at rest.** Kleppmann, *DDIA* ch.3 (storage):
  what a store keeps should be the derived form the system actually
  needs. The gateway needs only to *verify* a key, so it stores its
  SHA-256 digest and compares digests with `hmac.compare_digest`
  (constant-time, no early exit across entries). A config/DB leak yields
  no usable credential. Plaintext keys exist only in the client's hands
  and the operator's env at startup.
- **D10 — Tenant is a cache partition key, not a filter.** Kleppmann
  ch.6 (partitioning): isolation that depends on every read remembering
  a filter is one forgotten filter away from a cross-tenant leak — the
  same failure class as the entity guard (v3), one level up. The store
  key is `(tenant_id, prompt)` in memory and in SQLite (primary key
  migrated in place; pre-component-5 rows land in the "default"
  tenant), so a lookup for tenant B cannot even *address* tenant A's
  entry. Proven by test: identical prompt, tenant B gets a miss and a
  fresh provider call, never A's cached answer — in-memory, end-to-end
  through the gateway, and across a persisted restart.
- **D11 — Tenant quota is not the rate limit.** Huyen ch.6 (inference
  cost) + Kleppmann ch.11 (admission): the existing per-client token
  bucket bounds one caller's *burst rate* (fairness — one noisy agent
  cannot starve others). The per-tenant quota (`GW_TENANT_QUOTA_CAPACITY`)
  is a separate bucket keyed by tenant that bounds a tenant's
  *aggregate consumption across all its clients/keys* (budget / plan
  limit — two keys of one tenant share one quota, unit-tested). Both
  reject with 429, distinguished by the error body: `rate_limited` vs
  `tenant_quota_exceeded`. **Charging rule (revised 2026-12-15, user
  decision, superseding the original admission-charging design): the
  quota counts provider work only — it is charged on a cache miss and
  on a verify-then-serve fetch, and cache hits are FREE.** Rationale:
  the quota is a consumption budget, and a hit consumes nothing (its
  telemetry cost is already $0); charging for hits would tax exactly
  the behaviour the gateway exists to create. Abuse is still bounded:
  the per-client rate limiter charges every request, hits included,
  so a tenant cannot hammer the cache at unbounded rate. The original
  rule (charged at admission, hits included) was probed on 2026-12-14:
  a tenant with capacity 3 burned its whole budget on 1 miss + 2 hits;
  the user chose this revision the same week.
- **D12 — RBAC by least privilege on the operator surface.** Huyen
  ch.7: the systems that *use* a model service are not the ones that
  should *operate* it. Roles: `reader` (chat + stream), `operator`
  (reader + cache invalidation, scoped to its own tenant), `admin`
  (operator + `/metrics`, cross-tenant invalidation). Metrics are
  admin-only because they aggregate every tenant's usage and cost.
  `/health` stays open: it is a liveness probe carrying no tenant data.

## Failure log (kept, not hidden)
- v1 backpressure test exposed a design subtlety: with `queue_max_waiting=0`
  a request arriving at a *free* semaphore still proceeds — waiting-room
  semantics only reject when work is actually queued. Documented in the test.
- Semantic cache false-hit risk is real below threshold ~0.8 on short
  prompts; default threshold is 0.82 and is a config knob, not a constant.

## Known limits / next
- In-memory state (cache, buckets, breakers) is per-process: horizontal
  scaling needs the Redis swap noted in option 4.
- Component 5 limits, stated plainly: keys come from env config at
  startup — there is no key-rotation/revocation API and no SSO/OIDC
  (Pedestal's public claims name SSO; this build implements local
  API-key auth + RBAC only, and does not claim SSO). Quota and auth
  state are per-process, like the rate limiter. The tenant quota is a
  request-count bucket, not a token/cost budget.

## Failure log — additions from the first bench (2026-12-09)
- Load-test client initially crashed on this machine's `no_proxy` env
  (httpx parses bracketed IPv6 entries badly); fixed by constructing the
  client with `trust_env=False` — a load tool must not inherit proxy env.
- Overload run confirmed the queue is the first saturation point by design
  (41 fast 503s, 0 provider errors at concurrency 60). See BENCH.md.
