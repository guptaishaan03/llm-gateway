# Bench — real runs, 2026-12-09 (America/Los_Angeles)

Environment: local VM (1.5 shared vCPU), Python 3.12, mock providers
(primary simulated latency 20 ms, secondary 30 ms). These numbers measure
**the gateway** — admission, caching, queueing, routing, telemetry — not a
real LLM API's latency. Raw output: `results/loadtest.json`,
`results/loadtest-overload.json`.

## Run 1 — standard load
Command: `python loadtest/load_test.py --requests 300 --concurrency 20 --repeat-ratio 0.5`
(server defaults: max_concurrency 8, queue_max_waiting 32, cache threshold 0.82)

| Metric | Value |
|---|---|
| Requests | 300 |
| Errors | **0** |
| Throughput | **36.6 req/s** |
| Client latency p50 / p95 / p99 | 388.9 ms / 1095.6 ms / 1519.0 ms |
| Server latency p50 / p95 / p99 | 24.7 ms / 392.5 ms / 716.9 ms |
| Cache hit rate | **55.3%** (166 hits / 300) |
| Provider calls | 134 (all primary, 0 fallbacks, 0 failures) |
| Total cost (mock pricing) | $0.0230 for 300 requests |

## Run 2 — overload (what breaks first)
Command: `python loadtest/load_test.py --requests 240 --concurrency 60 --repeat-ratio 0.2`

| Metric | Value |
|---|---|
| Requests | 240 at concurrency 60 |
| Succeeded | 199 |
| **Backpressure-rejected (503, fast)** | **41** |
| Provider errors | **0** |
| Throughput | 39.9 req/s |

**What breaks first, and why:** the bounded queue. At concurrency 60 the
8-slot provider semaphore saturates, the 32-deep waiting room fills, and
the gateway sheds the excess as immediate 503 + Retry-After instead of
letting latency grow unboundedly — exactly the D1 design intent. Nothing
downstream fails: zero provider errors, and accepted requests still
complete. The fix at real scale is raising provider concurrency / adding
gateway replicas (which requires the Redis state swap in ARCHITECTURE.md),
not enlarging the queue — a bigger queue would only convert the same
overload into higher p95.

## Tests & eval gate (same day)
- `pytest -q` → **8 passed** (basic completion, exact + paraphrase cache
  hits, 429 rate limiting, provider fallback, 502 when all providers down,
  backpressure semantics, telemetry cost/latency).
- `python evals/run_eval.py --gate 1.0` → **6/6 passed (1.00)**.

## Bottlenecks noted honestly
- Client p50 (389 ms) >> server p50 (25 ms) in Run 1: most of the gap is
  queue wait behind the 8-slot semaphore plus local HTTP overhead — the
  semaphore, not the provider, is the throughput ceiling in v1.
- Semantic cache lookup is a linear scan over entries (384-dim cosine);
  fine at 512 entries, needs an ANN index (e.g. hnswlib/faiss) at scale.

## P2 run — supply-chain ops traffic, cache ON vs OFF (2026-12-09)
Command: `python loadtest/ops_bench.py --requests 600` (in-process A/B;
cache OFF = similarity threshold 2.0, the naive pay-full-price baseline;
traffic = status/ETA/inventory/PO questions over 24 entities in multiple
paraphrases; every response verified against the entity asked).
Raw output: `results/ops_bench.json`.

| Metric | Cache ON | Cache OFF |
|---|---|---|
| Provider calls | **58** | 600 |
| Cache hit rate | **90.3%** | 0% |
| Entity errors (wrong entity's answer) | **0** | 0 |
| Total cost (mock pricing) | $0.0054 | $0.0551 |
| Cost per 1k requests | $0.0091 | $0.0919 |
| Avg latency | 2.19 ms | 20.96 ms |

**Cost saving: 90.1%. Provider-call reduction: 90.3%.** The entity guard
is what makes this safe: without it, the same hit rate would come with
wrong-order answers; the bench counts those as errors, and there are none.
