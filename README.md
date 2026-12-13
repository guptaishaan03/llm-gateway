# llm-gateway — the gateway that refuses to serve the wrong order's status

![llm-gateway](docs/assets/hero.webp)

[![CI](https://github.com/guptaishaan03/llm-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/guptaishaan03/llm-gateway/actions/workflows/ci.yml)
![tests](https://img.shields.io/badge/tests-43%20passing-brightgreen)
![eval](https://img.shields.io/badge/eval-pass%5Ek%201.0%20(oracle--graded)-brightgreen)
![python](https://img.shields.io/badge/python-3.12-blue)

> A plain semantic cache, pointed at supply-chain traffic, serves **another
> order's status 83% of the time it hits**. This gateway was built to make
> that number **zero** — and to publish what the fix costs.

## The numbers (every one reproducible — see [BENCH.md](BENCH.md))

| Result | Number |
|---|---|
| Wrong-entity answers from an unguarded semantic cache (600 frozen ops requests) | **492 (83% of hits)** |
| Wrong-entity answers with the entity guard on | **0** |
| Cost saved by the guarded cache | **90.1%** |
| Stale high-stakes answers caught by verify-then-serve | **40 / 40** — and priced: saving drops to 73.5% |
| Cascade routing vs expensive-only, at equal accuracy | **57.3% cheaper** |
| Eval gate | pass^1 = pass^4 = **1.0**, independent oracle, mismatch 0 |
| Real provider | Groq behind the chain (`GW_PROVIDER=groq`), live smoke 3/3 |

## How a request flows

```mermaid
flowchart LR
    A[Client] --> B[Rate limiter<br/>per-client token bucket]
    B --> C[Bounded queue<br/>CoDel delay shedding]
    C --> D{Entity-guarded<br/>semantic cache}
    D -- hit, verified --> E[Response]
    D -- miss --> F[Cascade router<br/>cheap tier + confidence]
    F -- confident --> E
    F -- escalate --> G[Provider chain<br/>fallback + circuit breaker]
    G --> H[Groq · real LLM] 
    G --> I[Mock providers<br/>deterministic bench path]
    H --> E
    I --> E
    E --> J[(Telemetry<br/>cost · latency · p50/p95/p99)]
```

**Docs:** [BENCH.md](BENCH.md) (all measurements) ·
[docs/SHOWCASE.md](docs/SHOWCASE.md) (the three production blockers, answered) ·
[ARCHITECTURE.md](ARCHITECTURE.md) (decision log + failure log, two-book rule) ·
[docs/ROADMAP.md](docs/ROADMAP.md) (what's done, what's next) ·
[docs/IDEOLOGY.md](docs/IDEOLOGY.md) (the build standard)

---

A production-grade LLM gateway service: **semantic caching, per-client rate
limiting, a bounded queue with backpressure, provider fallback with circuit
breakers, and per-request cost/latency telemetry** — with an **eval harness
as a CI regression gate** and **published load-test numbers**.

Built as measured evidence for systems + AI-platform engineering: every
headline claim in this README is backed by a test, a bench, or a number in
[BENCH.md](BENCH.md).

## Run it
```bash
pip install -e ".[dev]"
uvicorn gateway.main:app --app-dir src --port 8000
# or: docker build -t llm-gateway . && docker run -p 8000:8000 llm-gateway
```

```bash
curl -X POST localhost:8000/v1/chat -H 'Content-Type: application/json' \
  -d '{"prompt": "What is the capital of France?", "client_id": "demo"}'
curl localhost:8000/metrics   # p50/p95/p99, cache hit rate, cost, per-provider health
```

## Verify it
```bash
pytest -q                          # cache, rate limit, fallback, breaker, telemetry
python evals/run_eval.py           # golden-set regression gate (CI runs this)
python loadtest/load_test.py --requests 300 --concurrency 20   # needs server running
```

## P2 target: supply-chain ops agents
v2 targets supply-chain ops agents (Pedestal AI / Modern Industrials
lane) — see [docs/P2_SUPPLY_CHAIN.md](docs/P2_SUPPLY_CHAIN.md). Headline:
entity-guarded semantic caching cuts provider calls **90.3%** and cost
**90.1%** on realistic ops traffic with **0 wrong-entity answers**
([BENCH.md](BENCH.md)).

**Start with [docs/SHOWCASE.md](docs/SHOWCASE.md)** for the full story.
v3 measured the failure the guard prevents (an unguarded cache serves
**83% wrong answers** on the same traffic; guard effect = 492 wrong
answers prevented) and added an oracle-graded pass^k eval gate. v4
added production-weighted eval with bootstrap CIs, a confidence
cascade (**57.3% cheaper at fixed accuracy**), verify-then-serve for
high-stakes cache hits (40/40 stale answers caught, overhead priced),
goodput-at-SLO reporting, and CoDel-style delay shedding (the A/B
winner, now the default). The companion agent system is
[supply-chain-ops-agents](https://github.com/guptaishaan03/supply-chain-ops-agents);
its `demo_gateway.py` runs both together live.

## Design
See [ARCHITECTURE.md](ARCHITECTURE.md) — request path, 12 alternatives
considered, a decision log citing Kleppmann (*DDIA*) and Huyen (*Designing
ML Systems*) per decision, a failure log, and honest limits (in-memory v1,
mock providers for reproducible benches, Redis/auth/streaming as scoped
next steps).

## Endpoints
- `POST /v1/chat` — `{prompt, client_id}` → `{response, provider, cache_hit, cost_usd, latency_ms}`; `429` rate-limited, `503` backpressure, `502` all providers down
- `GET /metrics` — request counts, latency percentiles, cache stats, token/cost totals, provider health
- `GET /health`
