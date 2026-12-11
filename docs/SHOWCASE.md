# Showcase — an LLM gateway and agent system for supply-chain ops

Built by Ishaan Gupta, learning in public from the problems Pedestal AI
writes about. Two repos, one loop:

- **llm-gateway** — the serving layer: semantic cache, routing,
  backpressure, telemetry, eval gates.
- **supply-chain-ops-agents (OpsGraph)** — nine perceptive ops agents
  (order processing, delivery coordination, predictive maintenance,
  customs, document intelligence, continuous improvement, and more)
  over a versioned Context Layer, calling the gateway for every LLM
  request.

Pedestal's blog names three production blockers for LLM systems in
supply-chain ops. Each one is answered here with a measurement, not a
claim:

## 1. "Provider prompt caching has no semantic invalidation"
The gateway's cache is **entity-guarded**: similarity is only compared
within a partition of entity IDs (orders, shipments, POs, SKUs), and
OpsGraph's Context Layer publishes invalidate it through
`POST /v1/cache/invalidate` the moment business rules change.
Measured on 600 frozen ops requests, three arms:

| Arm | Hit rate | Wrong answers served |
|---|---|---|
| Cache off | 0% | 0 |
| Unguarded similarity cache | 98.5% | **492 of 591 hits (83%)** |
| Entity-guarded (this system) | 90.3% | **0** |

The unguarded arm is what a naive semantic cache does in production:
it looks maximally efficient while answering five of six hits with
another entity's status. The guard's value is a measured effect —
492 wrong answers prevented, 90.1% cost saving retained (73.5% with
verification on, see §3).

## 2. "You cannot validate what the model did"
Every eval in this project is graded by an **independent oracle** — a
from-spec re-implementation that shares no code with the provider, so
a provider bug cannot hide behind its own grader. The CI gate runs
each golden prompt plus three paraphrases (pass^k consistency,
tau-bench style): pass^1 = 1.0, pass^4 = 1.0, oracle mismatches 0.
The gate has caught real bugs: a WMS question once got the TMS answer
(one-letter topic twins — now signature entities), and a paraphrased
order once received another order's confirmation ID (creations are
never cached now). Scores are also production-weighted with bootstrap
confidence intervals; the gate checks the interval's lower bound.

## 3. "You cannot see the cost until the invoice"
Per-request cost and latency telemetry from day one, and the routing
layer is benched the same way: a **confidence cascade** (cheap tier
first, escalate past tau = 0.45) holds oracle accuracy at the
expensive tier's 1.0 while costing **57.3% less**. High-stakes cache
hits (PO status, large inventory) are **verified before serving** —
40/40 seeded stale answers caught, 0 served — and verification's own
cost is published, not hidden: it moves the headline saving from
90.1% to 73.5%, which is the honest price of trusting a cache less.

## Serving behaviour, also measured
- **Goodput, not throughput**: at concurrency 30, throughput rises to
  42/s while goodput (requests inside the 500 ms SLO) falls to
  18.4/s. The bench reports the number users feel.
- **CoDel-style shedding**: under a 240-request overload, dropping
  stale waiters at the queue head serves 72 requests inside the SLO
  vs 32 for a depth-capped queue — so delay-based shedding is the
  default, chosen by its A/B, not by preference.

## See it run
```bash
# gateway: tests + eval gates + benches
cd llm-gateway && python -m pytest -q
python evals/run_eval.py --golden evals/ops_golden.jsonl --trials 4 --weighted
python loadtest/ops_bench.py --requests 600

# the joint demo: OpsGraph agents working through the gateway,
# cache absorbing round 2, a Context publish invalidating it live
cd supply-chain-ops-agents && python demo_gateway.py
```

## Honest limits
Providers are deterministic mocks, so latencies and prices are
simulated; the policies, gates, and failure modes are real and are
what the benches measure. Embeddings are a hashing stand-in — the
unguarded arm's negative-hit *magnitude* would differ under a
transformer embedder (the adversarial unit test proves the effect
itself is not an artefact). Channel transports in OpsGraph are
simulated behind their interfaces. Every limit is also stated in the
repos' BENCH.md and ARCHITECTURE.md, next to the numbers it qualifies.
