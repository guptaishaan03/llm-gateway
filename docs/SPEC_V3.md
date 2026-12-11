# SPEC V3 — Negative-hit reporting + pass^k eval gate
Status: BUILT (2026-12-10). All acceptance gates hold: A1 adversarial
tests green (unguarded NH-entity > 0, guarded = 0, all 7 intents
covered); A2 pass^1 = pass^k = 1.0 at k=4, ORACLE_MISMATCH = 0, in CI;
A3 BENCH.md v3 section published from results/ops_bench.json (unguarded
arm: 492 negative hits, 83.25% of hits, all NH-entity; guard effect
492); A4 not triggered — guarded NH-intent = 0, so the (entity, intent)
partition was NOT shipped and the zero is published in BENCH.md. The
pass^k gate additionally caught two classes the bench traffic could
not (knowledge-topic twins, order-entry confirmations); both fixed and
documented in BENCH.md. The cache-invalidation API (out of scope here)
had already landed early via the OpsGraph B4 build.

## 1. Problem
Two credibility holes in the current evidence:
- **Hit rate without a wrong-answer rate is a vanity metric.** GPTCache
  (NLP-OSS 2023, double-verified in docs/research/papers/semantic-caching.md)
  measured 39 wrong answers among 876 paraphrase hits at 0.7 cosine
  (4.5% negative hits). Our ops bench reports a 90.3% hit rate and "0
  entity errors", but it never runs the *unguarded* arm, so it cannot say
  how much of that safety comes from the entity guard vs from luck of the
  traffic mix — and it cannot detect the second failure class at all:
  **intent mismatch within the same entity** ("status of ORD-1001" served
  for "ETA of ORD-1001").
- **A single-run substring eval overstates reliability.** τ-bench
  (ICLR 2025, double-verified in docs/research/papers/agent-reliability-eval.md)
  shows tool agents are inconsistent across trials (GPT-4o pass^8 < 25% in
  retail) and argues for grading the *resulting state*, not the wording.
  Our gate is 20 prompts × 1 run × substring match.

## 2. Goals
G1. The ops bench reports **negative-hit rate, split by cause** (cross-entity
    vs same-entity intent mismatch) **and by entity type**, for three arms:
    cache OFF, cache ON unguarded, cache ON guarded — so the guard's value
    is a measured number, not an assertion.
G2. The eval gate grades **end state via an independent oracle** and reports
    **pass^k consistency across paraphrases**, with CI gating on pass^k.
G3. Every published number stays reproducible: one command per arm, raw
    JSON in results/, BENCH.md updated from that JSON only.

## 3. Non-goals
- No cache-invalidation API (Pedestal's critique; separate spec — it is
  the likely v3 item 3, deliberately not bundled here).
- No learned cascade routing, no goodput bench, no CoDel shedding
  (SYNTHESIS §2 items 4–6).
- No real-provider runs; mock providers stay the bench substrate.
- No change to the public API shape of /v1/chat or /metrics (additive
  fields only).

## 4. Definitions (normative)
- **Negative hit**: a cache hit where the served response is not the correct
  answer for the asked prompt. Two disjoint causes:
  - **NH-entity**: served response's entity signature ≠ asked signature.
  - **NH-intent**: signatures match, but the served response's intent ≠
    asked intent (e.g. status answer served for an ETA question).
- **Intent**: one of {status, eta, inventory, po_status, order_entry,
  knowledge, generic}, assigned by `intent_of(prompt)` in a new
  `src/gateway/intents.py`, using the same keyword families as the ops
  responder but implemented independently (see §6, oracle independence).
- **Oracle answer**: the correct response for a prompt, computed by
  `evals/oracle.py` — a from-spec re-implementation of the ops rules
  (statuses/ETA/stock derived from the entity ID hash), NOT by calling the
  provider. Divergence between oracle and provider = a bug in one of them;
  the gate reports it as ORACLE_MISMATCH, never silently as a pass.
- **pass^1**: fraction of golden items whose single canonical prompt is
  graded correct against the oracle end state.
- **pass^k**: fraction of golden items for which the canonical prompt AND
  all k−1 paraphrase variants are graded correct. Default k = 4
  (1 canonical + 3 paraphrases per item). This adapts τ-bench's pass^k to
  a deterministic provider: the variation axis is phrasing, which is the
  axis our cache actually risks (recorded honestly as pass^k-paraphrase,
  never claimed as stochastic pass^k).

## 5. Design

### 5.1 Item 1 — negative-hit measurement (loadtest/ops_bench.py v2)
- Three arms, same 600-request traffic (seed fixed, traffic file frozen to
  `loadtest/ops_traffic.jsonl` so arms are comparable run-to-run):
  1. `off` — threshold 2.0 (current baseline arm, unchanged).
  2. `unguarded` — NEW: `Settings(entity_guard=False)`, threshold 0.82.
     Requires one config flag plumbed into SemanticCache: when False, the
     signature partition check is skipped. This is the GPTCache-equivalent
     arm and exists only for measurement; production default stays True.
  3. `guarded` — current behaviour.
- Every response in every arm is oracle-graded. A hit is classified
  NH-entity / NH-intent / clean by comparing (asked signature, asked
  intent) with the *stored entry's* (signature, intent) — the cache must
  therefore record intent alongside signature in CacheEntry (additive
  field, computed at put() time).
- Output per arm: hits, negative hits by cause, negative-hit rate overall
  and per entity type (ORD/SHP/PO/SKU/INV/TRK/none), provider calls, cost,
  avg latency. Plus a guard-effect line: NH(unguarded) − NH(guarded).
- **Intent partition decision (D-V3-2):** if the guarded arm shows any
  NH-intent > 0, the fix ships in this same v3: the cache partition key
  becomes (entity_signature, intent). The spec pre-approves that fix so
  the measurement and its remedy are one unit of work. If NH-intent = 0
  at threshold 0.82 on this traffic, the partition change is NOT made and
  the zero is published with its traffic caveat.

### 5.2 Item 2 — eval gate v2 (evals/run_eval.py v2)
- Golden format v2: each item gains `variants: [3 paraphrases]` and
  `grade: {entity: "ORD-1001", intent: "status"}`. The 20 ops items are
  extended; the 6 generic items keep substring grading (they have no
  oracle) and are reported separately — the two grading modes never mix
  in one pass rate.
- Runner flags: `--trials k` (default 4 = canonical + 3 variants),
  `--gate-passk 1.0`, `--gate-pass1 1.0`. Exit 1 if either gate fails.
- Grading an ops item = oracle end-state check: response names the graded
  entity AND its status/ETA/stock value equals the oracle's value.
  Substring `expect_contains` remains as a secondary display check only.
- Output: per-item pass^1 / pass^k table, aggregate pass^1, pass^k,
  consistency rate (items passing canonical but failing ≥1 variant —
  the τ-bench flakiness signal), ORACLE_MISMATCH count (must be 0).
- CI: ops gate runs with `--trials 4 --gate-passk 1.0`; generic gate
  unchanged.

## 6. Alternatives considered (innovation rule)
| # | Approach | Verdict |
|---|---|---|
| 1 | Report only guarded-arm entity errors (status quo) | Rejected — cannot attribute safety to the guard; misses NH-intent entirely |
| 2 | Three arms incl. unguarded GPTCache-equivalent | **Chosen — turns the guard into a measured effect size** |
| 3 | Human-labelled negative hits | Rejected for the gate (slow, unrepeatable); fine as a later audit |
| 4 | Grade eval by calling the provider as its own oracle | Rejected — self-grading hides provider bugs; independent oracle chosen |
| 5 | Stochastic pass^k via provider temperature/jitter | Deferred — mock provider is deterministic; paraphrase-axis pass^k is the honest adaptation now |
| 6 | LLM-as-judge grading | Rejected — non-deterministic, unpriced in CI, and weaker than an exact oracle where one exists |
| 7 | Intent in partition key unconditionally | Conditional — ships only if §5.1 measures NH-intent > 0 (data before design) |

## 7. Decision log (two-book rule)
- **D-V3-1** Three-arm measurement. Huyen, *Designing ML Systems* ch.7:
  an intervention (the guard) is only claimed with a control (unguarded).
- **D-V3-2** Composite partition key (entity, intent) if measured.
  Kleppmann, *DDIA* ch.3 + Huyen ch.6: a cache key must capture everything
  the answer depends on — entity *and* question type.
- **D-V3-3** Independent oracle. Kleppmann ch.9 (consistency/checking):
  verification must not share the failure modes of the thing verified.
- **D-V3-4** pass^k-paraphrase. τ-bench (ICLR 2025): reliability is
  consistency across trials; adapted to the phrasing axis and labelled
  as such — no metric is renamed into a stronger claim than it is.

## 8. Acceptance gates (all must hold to call v3 done)
- A1. `pytest -q` green, including new tests: unguarded arm reproduces
  NH-entity > 0 on adversarial traffic (two entities, same template);
  guarded arm NH-entity = 0 on the same traffic; intent classifier
  unit tests for all 7 intents.
- A2. Ops eval gate v2: pass^1 = 1.0 and pass^k = 1.0 at k=4 on the
  20-item ops set, ORACLE_MISMATCH = 0, in CI.
- A3. BENCH.md gains a v3 section built only from results/ops_bench.json:
  three arms, NH by cause and entity type, guard-effect line. If the
  unguarded arm shows NH = 0 on standard traffic, the adversarial-traffic
  result (A1 traffic) is published instead and the standard-traffic zero
  is stated plainly — no hiding a null result.
- A4. If NH-intent > 0 in the guarded arm, the (entity, intent) partition
  ships and A1–A3 re-run; the before/after numbers are both published.

## 9. Build order
1. `intents.py` + CacheEntry.intent + `entity_guard` setting (default True).
2. `evals/oracle.py` + adversarial-traffic unit tests (A1).
3. ops_bench v2 three arms + per-entity-type NH reporting → run, read NH-intent.
4. Conditional intent partition (per §5.1) + re-run.
5. Golden format v2 (variants + grade blocks) + run_eval v2 (pass^k, oracle grading).
6. CI wiring, BENCH.md v3 section, README/SYNTHESIS updates, push.

## 10. Risks
- HashingEmbedder similarity may make unguarded NH smaller than real
  transformer embeddings would (or larger). Mitigation: A3's adversarial
  traffic guarantees a measurable floor; the caveat is printed in BENCH.md.
- Oracle/provider rule drift over time. Mitigation: ORACLE_MISMATCH is a
  hard gate (A2), so drift fails CI loudly instead of passing silently.
- Paraphrase variants that accidentally change intent would corrupt
  pass^k. Mitigation: variants are hand-written per item and the intent
  classifier's label for each variant is asserted in tests.
