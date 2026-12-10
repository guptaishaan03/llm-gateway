# Business-problem harvest — recently funded agent startups (Nov–Dec 2026)

Method: funding announcements Nov 17 – Dec 9, 2026 (TechCrunch / AI Insider
Funding Pulse / company reports via search). Filter: the startup's product
runs LLM/agent calls at volume, so the gateway's four mechanisms (semantic
cache, bounded queue/backpressure, provider fallback, per-client cost
telemetry + eval gate) map to a problem they actually pay for.
Funding facts are as reported by those sources; not independently audited.

## The problems (ranked by fit x pain x reachability)

### P1 — Multi-tenant cost control for agent platforms serving SMBs
- Evidence: Hatz AI, $24M Series A (Nadia Partners, Nov 2026) — AI OS for
  SMBs sold through MSPs who must keep "control of data, security and
  spending" per tenant.
- Pain: one tenant's agent loop can burn the shared provider budget; MSPs
  need per-tenant rate limits, budgets, and cost attribution.
- Gateway fit: per-client token buckets + per-request cost telemetry are
  already built, keyed by client_id. Missing: tenant budget caps + alerts.
- Why #1: the buyer (MSP/platform) feels the cost directly, multi-tenancy
  is the product, and seed/A-stage teams rarely build this layer well.

### P2 — Repetitive ops-agent calls in supply chain / manufacturing
- Evidence: Pedestal AI, $4.7M seed (Eclipse, Nov 17, 2026) — agents inside
  ERP/TMS/WMS/email doing order entry, delivery coordination, shipping
  support. Modern Industrials, $6M seed (Glasswing, Nov 19, 2026) — custom
  agents for quoting/order entry for manufacturers/distributors.
- Pain: ops prompts repeat heavily (same order/status shapes all day);
  every repeat is a full-price provider call; spikes at shift starts.
- Gateway fit: semantic cache (measured 55.3% hit rate on repetitive
  traffic) + bounded queue for spikes. Missing: domain eval golden sets.
- Why #2: highest cache-hit potential of any lane; small teams, reachable.

### P3 — Governed, auditable agent runs in banking / compliance
- Evidence: Narrative, $30M seed+Series A (Threshold/Slow, Dec 2026) —
  agents running repeatable risk/compliance reviews at banks. Obin, $28M
  Series A (Peak XV, Dec 8, 2026) — governed agent platform for banks.
- Pain: regulated buyers demand audit trails, eval evidence before deploy,
  and failover that never silently drops a review.
- Gateway fit: eval gate + telemetry records + fallback. Missing: immutable
  audit log export, per-review cost/latency evidence pack.
- Why #3: biggest budgets, slowest sales cycle; evidence bar is highest.

### P4 — Consumer travel-agent latency + provider failover
- Evidence: Voyage Labs, $12M seed (Kleiner Perkins, Nov 17, 2026) — Atlas,
  a personal travel-planning agent.
- Pain: consumer latency sensitivity, spiky demand, heavy repeat queries
  (destinations, policies, itineraries), provider outages = dead product.
- Gateway fit: cache + fallback + backpressure. Missing: streaming.
- Why #4: great demo lane, but consumer travel margins are thin.

### P5 — Batch document-processing backpressure
- Evidence: Unsiloed AI, $7.5M seed (Felicis/YC, Nov 18, 2026) — documents
  to structured data for agents; customers include voice-agent builders.
- Pain: bursty document batches; downstream LLM/agent calls need queueing,
  cost-per-document accounting, and retry-safe failover.
- Gateway fit: bounded queue + telemetry. Cache fit is weaker (documents
  differ), so this is a queue/cost product, not a cache product.

### P6 — Runaway agent-loop budget burn (cross-cutting)
- Evidence: Concept, $18M seed (a16z, Dec 8, 2026) — Operator, an agent
  onboarded like an employee for ongoing roles. Any long-running agent can
  loop and consume a monthly budget in hours (widely reported failure mode
  in 2026 LLM cost literature).
- Pain: no hard stop between an agent loop and the provider invoice.
- Gateway fit: rate limits are the stop; missing: hard per-agent budget
  caps with kill-switch semantics. Could pair with any of P1–P5.

## Adjacent, not customers (partnership / competitive watch)
- Ora ($75M seed+A, Dec 2, 2026) — agent-ready web; overlaps the B2A
  storefront project, a partner shape, not a gateway buyer.
- KERNEL ($60M Series B, Dec 1, 2026) — agent runtime (browsers/identity/
  payments); adjacent runtime layer, potential integration or competitor.
- White Circle ($60M Series A, Dec 8, 2026) and Formal ($35M Series A,
  Dec 8, 2026) — agent supervision / access control; governance neighbours.
- LangChain ($300M Series C, Nov 2026) — agent management platform; the
  gateway would sit underneath it, not compete with it.

## Decision needed
Pick ONE problem (P1–P6) as the gateway's v2 target: it decides the next
build (tenant budgets for P1, domain eval sets for P2, audit pack for P3,
streaming for P4, batch API for P5, budget kill-switch for P6).
