# Roadmap / task list — llm-gateway

The single consolidated list. Detail lives in the linked docs; this file
only tracks state. Updated 2026-12-14.
Build standard: docs/IDEOLOGY.md (the five rules every session here follows).

## Done

- [x] **v1** — semantic cache, per-client rate limiting, bounded queue with
  backpressure, provider fallback + circuit breaker, cost/latency
  telemetry (p50/p95/p99), eval harness as CI gate, Dockerfile.
  → ARCHITECTURE.md, BENCH.md
- [x] **v2 (P2 lane)** — entity-guarded semantic cache for supply-chain ops
  traffic; ops A/B bench: 90.3% hit rate, 90.1% cost saving, 0 entity
  errors. → docs/BUSINESS_PROBLEMS.md (P2 chosen 2026-12-09)
- [x] **v3** — three-arm negative-hit bench (unguarded 492 wrong answers vs
  guarded 0, guard effect 492); oracle-graded eval gate v2 (pass^k = 1.0);
  cache-invalidation API. → docs/SPEC_V3.md
- [x] **v4** — production-weighted eval + bootstrap CIs; cascade routing
  (57.3% cheaper at fixed accuracy); verify-then-serve for high-stakes hits
  (40/40 stale caught, priced); goodput bench; CoDel delay shedding as
  default. → docs/SPEC_V4.md
- [x] **Component 1** — transformer embedder (all-MiniLM-L6-v2) behind the
  Embedder interface: unguarded wrong-answer rate falls 83% → 59% with real
  embeddings; guarded stays 0 on both embedders. Hashing remains default.
- [x] **Component 2** — persistent cache (SQLite/WAL): identical hit rates,
  +0.08 ms, restart mid-traffic keeps a 96.7% second-half hit rate.
- [x] **Component 3** — real provider: Groq behind the chain via the
  connector's vault-held key (`GW_PROVIDER=groq`, mock fallback); live
  smoke 3/3. Mocks remain the bench path.
- [x] **Push-loop audit round** (2026-12-12) — probes before fixes:
  persistence cap trim, embedder-identity guard on persisted entries,
  invalidate-by-intent completed end to end. Baselines re-measured, both
  repos green.
- [x] **Research base** — 6 company profiles, 25 verified papers,
  synthesis; Pedestal delta + market-demand refresh 2026-12-13.
  → docs/research/

## Next (queued, in order)

- [x] **Component 4 — streaming** (2026-12-14): SSE via
  `POST /v1/chat/stream`; cache semantics as specced (completed responses
  only, mid-stream failures cache nothing); TTFT in telemetry; bench in
  BENCH.md / results/stream_bench.json. Cascade does not apply on the
  streaming path yet.
- [x] **Component 5 — auth + tenant quotas + RBAC** (2026-12-14):
  opt-in via `GW_AUTH_ENABLED=1` + `GW_API_KEYS`
  (`key:tenant:role[:client_id]`); keys stored SHA-256-hashed,
  constant-time compare. Roles reader/operator/admin: invalidation is
  operator+ (tenant-scoped; admin cross-tenant), `/metrics` is
  admin-only. Cache partitioned by `(tenant, prompt)` in memory and
  SQLite — tenant B provably cannot hit tenant A's entry for an
  identical prompt (unit + end-to-end + persistence tests).
  Per-tenant quota (`GW_TENANT_QUOTA_CAPACITY`) is a separate
  aggregate bucket from the per-client rate limit; exceeded → 429
  `tenant_quota_exceeded`. Auth off = previous behaviour, suite
  unchanged (63 tests pass, eval gates green). Decisions D8–D12 in
  ARCHITECTURE.md. Honest limit: local API keys + RBAC only — no
  SSO/OIDC, no rotation API. (RBAC added 2026-12-13: Pedestal's
  public deployment claims name SSO + role-based access.)
- [x] **OpsGraph W8 — Predictions agent** (built 2026-12-14 in the
  ops-agents repo): backtest gate on held-out months (challenger MAE
  0.3414d vs incumbent 0.8396d, simulated history) + human-approved
  champion/challenger promotion. The gateway side needed nothing new.

## Later / conditional

- [ ] **Direct SDK provider (Claude or OpenAI)** — same `complete()`
  interface, key in a secrets manager; only when an API key exists.
  The Groq bridge is the verified real-provider path until then.
- [ ] **(Entity, intent) cache partition** — stays OFF: guarded
  negative-hit-intent measured 0 on both embedders (v3 and component 1).
  Revisit only if a future bench shows intent collisions.
- [ ] **Multi-node cache** — Redis behind the existing SemanticCache
  class when single-node SQLite stops being the honest boundary.
- [ ] **980-JD harvest rerun** — re-run the original Dec 9 job-market
  instrument like-for-like so category movement is measured, not inferred
  across corpora (gap flagged in docs/research/market-demand-2026-12-13.md).

## Waiting on Ishaan

- [ ] **Pedestal outreach** — draft at docs/OUTREACH_DRAFT.md (LinkedIn
  note 192 chars + email version). NOT sent; show-before-send rule.
- [ ] **B2A storefront live behind the gateway** — from the original
  Dec 9 plan; not started.
