# SPEC V4 — Weighted eval with CIs, cascade routing, goodput, CoDel shedding, cache verification
Status: BUILT (2026-12-10, on the user's "keep making improvements"
instruction). All gates hold: B1 weighted eval in CI with the
lower-bound rule (weighted pass^k 1.0, CI [1.0, 1.0], counted mix);
B2 cascade published — tau 0.45, accuracy 1.0 = expensive-only, cost
57.3% below it (criterion met); B3 goodput table published (throughput
and goodput diverge past concurrency ~30 — the finding); B4 delay
policy won the shedding A/B (72 vs 32 served-in-SLO) and is now the
default, depth cap kept as backstop; B5 verification 40/40 catches,
0 stale serves, overhead priced into the standard bench (saving
90.1% -> 73.5% with verification on); B6 29 tests green, every BENCH
number traced to a results file. Scope: SYNTHESIS §2 items 3–7,
in that ranked order. Items 1–2 shipped as v3; the cache-invalidation
API (originally queued after them) shipped early via OpsGraph B4.
Each item below is independently shippable and independently gated;
the build order in §8 sequences them by credibility-per-effort, as the
synthesis ranked them.

## 1. Problem
v3 proved the gateway is *correct* (0 negative hits guarded, pass^4 =
1.0, oracle-clean). What remains unproven is everything a buyer asks
next:
- "Your eval set is hand-balanced; my traffic isn't." — the golden set
  weights every intent equally; real ops traffic is status-heavy.
- "Your providers are two mocks with different latencies — where is the
  *routing* intelligence?" — fallback today is failure-driven only.
- "Throughput at what latency?" — BENCH.md reports req/s without an
  SLO, and the load mix is uniform short prompts.
- "Your queue sheds on depth; delay is what users feel." — backpressure
  triggers on queue count, not queueing delay.
- "A cached answer about a high-stakes entity is served on similarity
  alone." — vCache/MeanCache exist because some answers must be
  *verified* before serving, not merely similar.

## 2. Goals
G1. Eval scores are production-weighted with bootstrap confidence
    intervals — a score is an interval, tied to a stated traffic mix.
G2. Routing is a measured cascade: cheap first, escalate on low
    confidence, benched as cost saved *at fixed oracle accuracy*.
G3. Load results are reported as goodput at a stated SLO, on a mixed
    workload that can expose head-of-line blocking.
G4. The queue sheds on queueing delay (CoDel-style), benched against
    the current depth-based policy on identical overload traffic.
G5. High-stakes cache serves are verified before serving, with the
    verification cost itself measured — verification is a priced
    feature, not a slogan.

## 3. Non-goals
- No real providers; mock tiers stand in for cheap/expensive models,
  labelled as such everywhere (the routing *policy* is what is built
  and measured, not a claim about real model quality).
- No change to /v1/chat request/response shape (additive headers and
  /metrics fields only).
- No transformer embedder swap (its own bench-gated decision, D3).

## 4. Item 3 — Production-weighted eval + bootstrap CIs
- Traffic mix (from the frozen ops traffic file, counted, not guessed):
  the mix is computed from `loadtest/ops_traffic.jsonl` by intent and
  written into the eval config; the golden set is re-weighted to it
  (status-heavy), with per-intent strata kept reportable.
- Runner reports weighted pass^1 and pass^k with 95% bootstrap CIs
  (1,000 resamples over items, seed fixed), plus unweighted numbers for
  continuity with v3. CI gate: the CI *lower bound* of weighted pass^k
  must be ≥ 0.99 — a point estimate no longer passes the gate alone.
- Deliverable: `evals/run_eval.py` gains `--weighted` mode;
  `results/eval_weighted.json`; BENCH.md section with the mix table.

## 5. Item 4 — Learned cascade routing
- Two mock tiers gain a *confidence signal*: the cheap tier returns a
  self-score derived deterministically from prompt features (entity
  present? intent in its competence set? prompt length?) — a stand-in
  for a small model's calibrated confidence, labelled as simulated.
- Router policy: try cheap; if confidence < threshold τ, escalate to
  the expensive tier. τ is *learned* in the honest, small sense: swept
  on a calibration split of the frozen traffic to the cheapest τ that
  holds oracle accuracy at the expensive tier's level; the sweep and
  the chosen τ are published.
- Bench: three arms (cheap-only, expensive-only, cascade) on frozen
  traffic; report cost per 1k and oracle accuracy per arm. Success
  criterion: cascade accuracy = expensive-only accuracy, cost at
  least 30% below expensive-only — or the shortfall is published.
- Design constraint (Huyen ch.6): routing happens *after* the cache;
  a cache hit never routes.

## 6. Item 5 — Goodput at an SLO, mixed workload
- Load bench v2: mixed workload — 80% short ops lookups, 20% long
  document-style prompts (long inputs, simulated long generations) —
  run at increasing offered load.
- Report **goodput**: requests completed within the SLO (stated:
  p95 end-to-end ≤ 500 ms for short, ≤ 2 s for long) per second, per
  load level, next to raw throughput. BENCH.md replaces the single
  req/s headline with the goodput table; the v1 numbers stay for
  history with their (uniform-mix) caveat.

## 7. Item 6 — CoDel-style delay-based shedding
- Queue gains a delay signal: each waiting request carries its enqueue
  timestamp; the shedder drops (503, fast) when the *oldest* waiter's
  delay exceeds a target (e.g. 200 ms) persistently over an interval —
  CoDel's sojourn-time rule, simplified and cited as such.
- A/B on identical overload traffic (the v1 overload shape, 240 @
  concurrency 60): depth-based (current) vs delay-based. Report:
  served-within-SLO count, shed count, p95 of *served* requests.
  The winner becomes the default; the loser stays behind a flag with
  its numbers published either way.

## 8. Item 7 — Cache verification for high-stakes entities
- Policy: a cache hit whose intent is high-stakes (v1 list:
  order_entry-adjacent reads — po_status, and inventory for SKU
  quantities above a value threshold) is *verified* before serving:
  the provider is asked anyway and the cached answer is served only
  if it matches (vCache-style verify-then-serve); a mismatch counts
  as a verification catch and the fresh answer replaces the entry.
- Measured on adversarial traffic seeded with stale entries: catches,
  false-serves (must be 0 for high-stakes), and the added latency/cost
  of verification as % of the high-stakes subset.
- Non-high-stakes intents keep the v3 behaviour unchanged; the
  verification list is configuration, with its rationale in
  ARCHITECTURE.md.

## 9. Alternatives considered (innovation rule)
| # | Approach | Verdict |
|---|---|---|
| 1 | Keep point-estimate eval scores | Rejected — Amari's published method (bootstrap CIs) is the credibility bar |
| 2 | Route by prompt length only (static heuristic) | Rejected — FrugalGPT/RouteLLM evidence is for confidence-scored cascades; a length rule is the calibration baseline the sweep must beat |
| 3 | Train a real RouteLLM-style classifier | Deferred — no labelled production data exists yet; the τ-sweep on frozen traffic is the honest version at this scale |
| 4 | Report throughput with a p95 footnote | Rejected — goodput at a stated SLO is the serving literature's metric (Orca/vLLM lineage) |
| 5 | Shed on queue depth with a lower threshold | Rejected as the *only* change — depth is a proxy; CoDel sheds on the delay users actually feel, and the A/B decides |
| 6 | Verify every cache hit | Rejected — destroys the cache's cost case; verification is scoped to high-stakes intents and priced |

## 10. Decision log (two-book rule)
- **D-V4-1** Weighted eval + CIs. Huyen ch.7: an eval that doesn't
  match the production distribution measures the wrong thing, and a
  point estimate without an interval overstates certainty.
- **D-V4-2** Cascade after cache. Huyen ch.6: cheapest sufficient
  computation first — cache, then cheap tier, then expensive tier.
- **D-V4-3** Goodput over throughput. Kleppmann ch.1 (performance
  metrics): percentiles and SLO-relative measures describe what users
  experience; averages and raw rates do not.
- **D-V4-4** Delay-based shedding. Kleppmann ch.1 + CoDel (ACM Queue
  2012): control the sojourn time, not the buffer occupancy.
- **D-V4-5** Verify-then-serve for high-stakes reads. Kleppmann ch.9:
  the cost of a wrong answer is asymmetric; verification spend belongs
  where the asymmetry is.

## 11. Acceptance gates
- B1. Weighted eval in CI with the lower-bound gate (§4); mix table
  published from counted traffic, not asserted.
- B2. Cascade bench published with all three arms; the §5 success
  criterion either met or its shortfall published with the sweep.
- B3. Goodput table in BENCH.md at the stated SLOs on the mixed
  workload; raw throughput demoted to a secondary line.
- B4. Shedding A/B published on identical traffic; the default is
  whichever policy wins on served-within-SLO, and the result stands
  even if the incumbent wins.
- B5. Verification: 0 false-serves on high-stakes adversarial traffic;
  catches and verification overhead % published.
- B6. `pytest -q` green throughout; every number in BENCH.md traces to
  a results/ JSON produced by the command printed next to it.

## 12. Build order
1. Item 3 (weighted eval + CIs) — cheapest credibility per hour.
2. Item 4 (cascade) — the largest functional addition; needs Item 3's
   weighted accuracy as its fixed-accuracy yardstick.
3. Item 7 (verification) — small, and it hardens the cache story the
   cascade builds on.
4. Item 5 (goodput bench) — measurement-only, no behaviour change.
5. Item 6 (CoDel) — behaviour change last, decided by its A/B.

## 13. Risks
- Simulated confidence may make the cascade look better than a real
  small model's would. Mitigation: the confidence function's features
  are published, the calibration sweep is published, and all copy
  calls the tiers mocks.
- Bootstrap CIs on 20 items are wide. That is the point — if the
  interval is embarrassingly wide, the honest fix (more golden items)
  is named in the report rather than hidden.
- Goodput SLOs chosen post-hoc would be gaming; the SLOs in §6 are
  fixed by this spec before the bench is run.
