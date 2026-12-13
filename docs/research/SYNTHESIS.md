# Synthesis — what the blogs + 25 papers change, and the skills they prove

Sources: `company-profiles/` (6 companies, their own posts/pages, pains
labelled stated vs inferred) and `papers/` (25 papers, each double-verified
on two independent sources). Core goal: an LLM gateway that supply-chain
ops-agent startups will actually adopt.

## 1. What the companies taught us (that we did not know from funding news)

- **Pedestal AI attacks our exact problem in their own words.** Their
  engineering blog criticises provider prompt caching because it "has no
  notion of semantic invalidation: when a business rule changes, a cached
  prompt serves stale knowledge until explicitly flushed." They also name
  per-query cost (4x cost for *worse* answers at long context) and
  "validate-ability" (no audit trail = pilots stall) as production
  blockers. Pitch order for Pedestal therefore flips: **entity-guarded
  cache with invalidation first, eval gate second, cost telemetry third.**
  Queue/fallback are NOT their stated pains (inferred only) — do not lead
  with them.
- **Amari AI already routes by confidence** (cheap specialised model first,
  frontier model for the ~6% low-confidence tail, 13x cheaper at near-equal
  accuracy) and prices every call at list price. They are proof the market
  pays for routing + cost accounting, and their benchmark method
  (production-traffic-weighted, bootstrap confidence intervals) is the bar
  our eval gate should copy.
- **HappyRobot already preaches our disciplines** — per-conversation cost
  attribution, A/B evals against business outcomes, in-engine throttling
  and per-client concurrency limiters against "system shock." They are
  validation, not a naive buyer: the pitch there is an external,
  per-provider version of what they built in-house.
- **Modern Industrials / Everful / Nodal** state almost no infra pains
  publicly (Modern Industrials and Nodal have no real blog). Their
  relevance is workflow-shape inference, labelled as such in the profiles.
  Do not quote pains they never stated.

## 2. System-design upgrades the papers impose (v3 build queue, ranked)

1. **Report negative hits, per entity type** (GPTCache, NLP-OSS 2023:
   at 0.7 cosine, 39 of 876 paraphrase hits were *wrong*). Our entity
   guard exists to beat exactly this number — so the ops bench must
   publish negative-hit rate by entity type (ORD/SHP/PO/SKU/INV/TRK),
   not just hit rate. Small change, biggest credibility gain.
2. **pass^k consistency + end-state grading in the eval gate**
   (τ-bench, ICLR 2025: even GPT-4o passes <50% of tool-agent tasks and
   pass^8 < 25% in retail). Run each ops golden prompt k times, gate on
   all-trials-pass, and grade the resulting order/shipment state rather
   than substring match alone.
3. **Production-weighted eval set with bootstrap CIs** (Amari's Jev
   benchmark method + the eval cluster). Weight golden prompts to the
   real ops traffic mix (status >> ETA > inventory) and report intervals,
   not point scores.
4. **Learned cascade routing** (FrugalGPT 2023; RouteLLM, ICLR 2025;
   Amari's production routing). Upgrade the static provider fallback into
   cheap→expensive escalation scored per task type; bench it as cost
   saved *at fixed entity-answer accuracy*.
5. **Goodput, not throughput** (Orca OSDI'22; vLLM/SOSP'23; Sarathi-Serve;
   DistServe; FastServe). BENCH.md should report throughput *at a stated
   latency SLO*, and the load bench should mix short lookups with long
   document prompts to expose head-of-line blocking.
6. **Delay-based load shedding** (Tail at Scale, CACM 2013; SEDA,
   SOSP'01; CoDel, ACM Queue 2012; Breakwater, OSDI'20; DAGOR). The
   bounded queue is literature-backed; v3 candidate is shedding on
   queueing *delay* (CoDel-style) rather than queue depth alone.
7. **Cache verification for high-stakes entities** (vCache; MeanCache,
   IPDPS 2025; SCALM). Before serving a cached answer about money or
   compliance entities (PO, INV), verify it; serve unverified only for
   low-stakes status lookups. Thresholds become per-tenant, per-entity-
   type config, not one global 0.82.

## 3. Skills-to-flaunt map (what the market proves it wants → repo evidence)

| Skill the blogs/papers prove buyers want | Who proves it | Where llm-gateway shows it |
|---|---|---|
| Semantic caching + invalidation design | Pedestal blog (attacks prefix caching's stale rules); GPTCache negative-hit data | `src/gateway/cache.py`, `entities.py`; ops bench 90.3% hit rate, 0 entity errors |
| LLM cost engineering / per-request cost attribution | HappyRobot (per-conversation cost), Amari (13x routing saving), FrugalGPT | `telemetry.py` cost per request/client; A/B bench $ per 1k requests |
| Evaluation engineering (production-weighted, pass^k, end-state) | τ-bench; Amari's weighted benchmark; Pedestal's "validate-ability" blocker | `evals/` golden sets as CI gate (v3: pass^k + weighting, §2.2–2.3) |
| Backpressure, load shedding, tail-latency discipline | HappyRobot's in-engine throttling; Tail at Scale; SEDA; Breakwater | Bounded queue + fast 503; overload bench (41 shed, 0 provider errors) |
| Model routing / cascades / provider abstraction | Amari's confidence routing; RouteLLM; Amari's per-provider API incompatibility stories | `providers.py` chain + circuit breaker (v3: learned cascade, §2.4) |
| Data correctness under similarity (entity integrity) | GPTCache negative hits; Everful/Modern Industrials cross-entity risk | Entity signature partitioning + dedicated tests in `tests/test_ops.py` |
| Serving-systems literacy (goodput, continuous batching, HOL blocking) | Orca, vLLM, Sarathi-Serve, DistServe | ARCHITECTURE.md decision log; BENCH.md reports p50/p95/p99 (v3: goodput, §2.5) |

## 4. Honest gaps this research exposed in the project
- Cache invalidation on *business-rule change* (Pedestal's core critique)
  is only handled by TTL today — no explicit invalidation API. That is
  the single most pitch-relevant missing feature for the #1 target.
- Eval gate is substring-based, single-run — τ-bench says that overstates
  reliability. §2.2 fixes it.
- Fallback is static order, not scored routing — §2.4 fixes it.


## Addendum — 2026-12-13 (Pedestal delta + market refresh)

Sources: `company-profiles/pedestal-ai.md` Delta 2026-12-13 and
`market-demand-2026-12-13.md` (both in this folder).

**What changed at Pedestal, and what it imposes on the build:**
1. **Predictions is a new product line** — backtested models, weekly
   champion/challenger, human-approved promotion. OpsGraph has no
   counterpart → new coverage row 17 (Predictions agent: backtest on held-out
   months + champion/challenger with human-approved promotion), queued.
2. **Deployment/governance claims hardened**: VPC/on-prem, data never leaves
   the customer's environment, SSO + role-based access, every action logged.
   The gateway's queued component 5 (auth + tenant quotas) now maps to a
   named Pedestal claim — RBAC joins its scope.
3. **Pricing is public at the go-live layer**: $25K–$50K to production in
   1 month, free 1-week prototype. BUSINESS_MODEL.md updated — the
   "pricing not published" note now applies only to ongoing rates.
4. **Named customers** (Wayfair, Maersk, Matson, +3) and the Maersk customs
   story validate the CustomsCompliance + governed-Knowledge pairing already
   built; the furniture-retailer delivery-call detail (call 30 min before,
   text fallback) matches DeliveryCoordination's channel-fallback design.

**What the market refresh changes:**
5. The portfolio already aims at the measured demand centre — agents + MCP
   (OpsGraph ships an MCP server) + evals (the gateway's oracle-graded gate)
   + serving (goodput/CoDel/cascade) — and serving carries the largest pay
   premium (+15%, Landed). No pivot imposed; the gap-analysis baseline's
   APIs figure (26.6%) is superseded as a likely undercount (~47–50%).
6. New queue item (research, not code): re-run the original 980-JD harvest
   like-for-like so category movement is measured, not cross-corpus inferred.
7. "AI Reliability Engineer" (SLOs, deployment gates, incident response for
   agent failures) names exactly the gateway's telemetry + shedding +
   verify-then-serve surface — worth one line in the showcase mapping.
