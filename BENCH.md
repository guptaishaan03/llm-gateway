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

## V3 run — negative hits, three arms, pass^k gate (2026-12-10)
Source: `results/ops_bench.json` (`python loadtest/ops_bench.py --requests 600`,
frozen traffic `loadtest/ops_traffic.jsonl`, seed 42). Every response
oracle-graded by the independent oracle (`evals/oracle.py`);
ORACLE_MISMATCH = 0 in all three arms.

| Arm | Provider calls | Hits | Hit rate | Negative hits | NH rate | Cost / 1k | Avg latency |
|---|---|---|---|---|---|---|---|
| Cache OFF | 600 | 0 | 0% | 0 | — | $0.0919 | 20.97 ms |
| Cache ON, **unguarded** | 9 | 591 | 98.5% | **492** | **83.25% of hits** | $0.0014 | 0.67 ms |
| Cache ON, **guarded** (production) | 58 | 542 | 90.3% | **0** | 0% | $0.0091 | 2.24 ms |

- **Guard effect: 492 negative hits prevented** — every one of them
  NH-entity (cross-entity): ORD 151, SHP 125, SKU 126, PO 90. The
  unguarded arm is the GPTCache-equivalent control: left alone, a
  similarity cache on this traffic answers five of every six hits with
  *another entity's* answer while looking maximally "efficient"
  (98.5% hit rate, 9 provider calls). Hit rate without a wrong-answer
  rate is a vanity metric; this is the measured version of that claim.
- **NH-intent in the guarded arm: 0** on this traffic — so per SPEC_V3
  D-V3-2 the (entity, intent) partition was **not** shipped, and the
  zero is published with its caveat: the bench templates ask one intent
  per entity at a time in fixed shapes; the eval gate below is the
  sharper instrument for this class.
- **What the pass^k gate caught that the bench did not** (eval gate v2,
  20 items × 4 phrasings, oracle end-state grading): pass^1 = 1.0 but
  pass^4 initially 0.85, from two real cache-correctness classes —
  (1) *knowledge twins*: "WMS — what does it stand for?" was served the
  TMS answer (one-letter difference, empty entity signature); fixed by
  treating knowledge topics (TMS/WMS/3PL) as signature entities;
  (2) *order-entry confirmations*: a paraphrased order was served the
  first order's confirmation, including its order ID; fixed by never
  caching side-effecting creations. After both fixes:
  **pass^1 = 1.0, pass^4 = 1.0, consistency failures 0,
  ORACLE_MISMATCH 0** (CI-gated).
- Caveat (SPEC_V3 §10): the hashing embedder's similarity is cruder
  than a transformer's — it inflates both hit rate and negative hits in
  the unguarded arm. The adversarial-traffic unit test (two entities,
  one template) guarantees the effect is real, not an artefact of the
  traffic mix; magnitudes would differ under transformer embeddings.

## V4 run — weighted eval, cascade, verification, goodput, shedding (2026-12-10)
All numbers from `results/` files produced by the commands named in
SPEC_V4; mock providers throughout (see the v3 caveat — magnitudes are
this machine's, shapes are the findings; the box is a shared 1.5-vCPU
VM, so serving latencies carry that noise).

**Weighted eval (item 3)** — `results/eval_weighted.json`: the traffic
mix is *counted* from the frozen traffic (status 38.3%, inventory
26.5%, po_status 19.5%, eta 15.7%). Production-weighted pass^1 = 1.0,
weighted pass^4 = 1.0, 95% bootstrap CI [1.0, 1.0] (1,000 resamples).
CI gate: the interval's *lower bound* must clear 0.99 — a point score
alone no longer passes. Knowledge and order-entry items carry zero
traffic weight (the bench traffic never produces them) and remain
covered by the unweighted 1.0 gate.

**Cascade routing (item 4)** — `results/cascade_bench.json`: frozen
600 + a 90-request hard slice (multi-entity comparisons, long
incident prompts, order entries). Tau sweep published in the file;
**tau = 0.45 chosen** — the cheapest threshold holding oracle accuracy
at the expensive tier's 1.0. Cascade: accuracy 1.0, **cost 57.3% below
expensive-only** (criterion was >= 30% at fixed accuracy: met).
Cheap-only at tau 0.35 keeps 0.913 accuracy — the escalations are what
the missing 8.7 points cost. Tau 1.01 (escalate everything) costs
*more* than expensive-only: a cascade that always escalates is a tax,
not a saving.

**Cache verification (item 7)** — `results/verify_bench.json`: 40
high-stakes entries seeded stale (PO status, inventory): **40/40
caught, 0 stale answers served**, 20 low-stakes control hits served
free. The price, measured on the standard bench with verification on:
guarded-arm provider calls 58 -> 171 (the PO slice of hits is now
verified), cost per 1k $0.0091 -> $0.0244, headline saving 90.1% ->
**73.5%**, negative hits still 0. Verification is a priced feature;
that is the honest trade and it is now a number, not an adjective.
Policy hardening found by the bench itself: a cached inventory answer
that does not parse as an inventory answer is verified, not trusted.

**Goodput (item 5)** — `results/serving_bench.json`, mixed workload
(80% short / 20% long), SLOs fixed by the spec (short <= 500 ms):
at concurrency 10, goodput = throughput = 37.5/s (240/240 in SLO).
At concurrency 30, throughput *rises* to 42.0/s while goodput *falls*
to 18.4/s (105/240 in SLO) — the divergence is the finding: past the
knee, extra throughput is requests completing too late to count.
At 60+ the depth cap binds (32 served, rest fast-503).

**Shedding A/B (item 6)** — identical 240-request overload: depth
policy serves 32 within SLO (p95 412 ms); CoDel-style delay policy
serves **72 within SLO** (p95 392 ms) by dropping 176 stale waiters at
the head of the queue instead of refusing fresh arrivals at the door.
Delay won on the spec's headline metric in every run (64–72 vs a
stable 32), so **delay is now the default policy** (`GW_SHED_POLICY`),
with the depth cap kept as a memory backstop. First implementation
checked sojourn at enqueue and shed nothing — CoDel drops at the head,
and the bench caught the difference; the failure is recorded here
because it is the kind of thing the A/B exists for.

## Component build 1 — transformer embedder (D3), hashing vs MiniLM (2026-12-12)
Source: `results/ops_bench_transformer.json` (same frozen 600, same
threshold 0.82, `GW_EMBEDDER=transformer`, all-MiniLM-L6-v2 via
fastembed/ONNX; `pip install fastembed` + one-time model download).
The v3 caveat predicted real embeddings would shrink the unguarded
arm's numbers. It was half right:

| Arm (transformer) | Hit rate | Negative hits | NH rate | Cost saving |
|---|---|---|---|---|
| Unguarded | 97.8% | **346** | **59.25% of hits** | — |
| Guarded | 91.7% | **0** | 0% | 74.8% |

- Real embeddings cut the negative-hit rate (83.25% -> 59.25%) but do
  **not** come close to eliminating it: cross-entity same-template
  prompts sit at 0.850 cosine (probe, below), above the 0.82 threshold.
  The guard remains the mechanism; the embedder is not a substitute.
  Guard effect under transformer embeddings: **346 wrong answers
  prevented**.
- Guarded NH-intent is again **0** — the probe explains why: same-entity
  status-vs-ETA prompts measure 0.730, under threshold. Per D-V3-2 the
  (entity, intent) partition remains unshipped, now on two embedders'
  evidence instead of one.
- Probe (MiniLM cosines): paraphrase pair 0.871 (hit, wanted);
  cross-entity same template 0.850 (guard's job); same-entity
  status-vs-ETA 0.730 (miss, wanted); TMS/WMS twins 0.644 (miss even
  before their KB signature).
- Hashing stays the default (deterministic, dependency-free, CI-fast);
  the transformer is the documented production option, selected by
  GW_EMBEDDER, behind the unchanged Embedder interface.

## Component build 2 — persistent cache (SQLite), semantics unchanged (2026-12-12)
Source: `results/persistence_bench.json` (`python
loadtest/persistence_bench.py`, first 300 frozen requests).

| Arm | Hits | Hit rate | Avg latency |
|---|---|---|---|
| In-memory (v1–v4 behaviour) | 245 | 0.8167 | 8.18 ms |
| SQLite-backed (`GW_CACHE_DB`) | 245 | 0.8167 | 8.26 ms |
| SQLite, **restarted mid-traffic** | 100 + **145** | 0.667 + **0.967** | — |

- Identical hit counts: persistence changes where entries live, not
  what the cache decides — guard, TTL, LRU and invalidation semantics
  are per-entry data (signature, intent, created_at, embedding) and
  are stored with the entry. Invalidation and TTL expiry delete rows;
  a restart cannot resurrect them (all three are unit-tested across
  a rebuild).
- The restart arm is the proof: after the gateway object is discarded
  and rebuilt on the same file, the second half hits 96.7% — the
  warm-up the first half paid for (66.7%) is *kept*, not repaid.
- Cost: +0.08 ms average latency (~1%) at this scale. Boundary,
  stated: this is single-node durability (SQLite, WAL). A multi-node
  deployment swaps the file for Redis behind the same SemanticCache
  class; nothing else in the gateway changes.

*Measurement note (2026-12-12, push-loop re-run):* re-running the
three-arm bench on current code reproduces the guarded arm exactly
(542 hits, 0 negative hits, 73.5% saving) but the unguarded arm now
shows 402 negative hits instead of v3's 492. The difference is v4's
verification repairing the unguarded arm's high-stakes slice: PO-status
hits are verified before serving in every arm, so ~90 wrong PO answers
are caught and replaced before the grader sees them. The unguarded arm
is therefore no longer a pure no-guard control on the PO slice — the
v3 number stands as the pre-verification measurement, and this note
exists so the two numbers are never compared naively.

## Component 3 — real provider (Groq), 2026-12-13

`GroqProvider` puts a real LLM behind the provider chain, opt-in with
`GW_PROVIDER=groq` (mock stays the default and the bench path, so every
number above remains reproducible). The API key never enters the gateway
process: the provider calls the Groq connector's helper, which attaches
the vault-held credential via the surrogate exchange. Live smoke
(`loadtest/groq_smoke.py`, 3 real calls, `results/groq_smoke.json`):
**3/3 answered, 0 failures, 650–960 ms end-to-end** including subprocess
spawn, on `openai/gpt-oss-120b`. Honest limits: (1) the connected key is
Groq's free tier (~30 req/min, ~1k/day) — the chain falls back to the
mock secondary when it errors, and cost telemetry reports $0 because the
tier is free; (2) the real model has no access to the simulated ops data
— asked for ORD-1001's status it correctly said it has no order access.
Grounding a real model in the ops systems is what the OpsGraph MCP tools
are for; the mock ops responder remains the deterministic bench fixture.
Production shape: direct SDK client, key in a secrets manager, same
`complete()` interface.

## Component 4 — streaming, 2026-12-14

`POST /v1/chat/stream` (SSE: token / done / error events) with the cache
semantics decided in the ROADMAP before building: a hit streams the
cached answer in chunks; a miss streams provider tokens and caches
**only the completed response** — a mid-stream failure caches nothing
(unit-tested with a `__fail_mid__` hook that dies after two chunks).
Fallback works only before the first chunk; once tokens flow, a failure
propagates as an error event with the partial-token count. High-stakes
hits keep verify-then-serve (verified first, then streamed). Telemetry
now records TTFT (p50 in /metrics). Bench (`loadtest/stream_bench.py`,
20 fresh prompts per arm, one gateway per arm — the first cut shared a
gateway and the cache correctly served the second arm, which is how the
bug was caught; `results/stream_bench.json`): non-stream latency
**21.0 ms**, stream TTFT **20.7 ms**, stream total **58.2 ms**. Reading:
the mock provider "generates" in one 20 ms sleep, so TTFT cannot beat
the one-shot latency — the gateway adds ~0 overhead to first token, and
the longer stream total is the mock's 5 ms-per-chunk pacing standing in
for token generation. Real token-by-token providers are where TTFT wins;
the Groq path chunks the completed text gateway-side (its helper has no
streaming mode), so its TTFT includes the full completion — stated, not
hidden. Cascade routing does not apply on the streaming path yet.
