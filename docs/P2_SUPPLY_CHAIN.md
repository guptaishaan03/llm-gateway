# P2 target — supply-chain ops agents (chosen 2026-12-09)

## The customer shape
Seed/Series A startups putting agents inside supply-chain operations:
- **Pedestal AI** — $4.7M seed (Eclipse, Nov 2026); agents inside ERP/TMS/
  WMS/email doing order entry, delivery coordination, shipping support.
- **Modern Industrials** — $6M seed (Glasswing, Nov 2026); custom agents
  for quoting, order entry, demand planning for manufacturers/distributors.

## Their problem, in their terms
Ops traffic is *repetitive by construction*: the same status / ETA /
inventory / order-entry questions, over the same live orders, shipments
and SKUs, all day — with spikes at shift starts and carrier cut-offs.
Every repeat is a full-price provider call, and a provider outage or 429
cascade stops the ops floor's tool, not just a chat widget.

## What v2 adds for this lane
1. **Entity-guarded semantic cache** (`src/gateway/entities.py`).
   The naive semantic cache is *dangerous* here: "status of ORD-1001" and
   "status of ORD-2002" are near-identical prompts with different correct
   answers. The cache is partitioned by entity signature (ORD/SHP/PO/SKU/
   INV/TRK ids); similarity is only compared inside a partition.
2. **Ops responder + ops eval set**: deterministic per-entity answers for
   order status, shipment tracking, ETA, inventory, PO status, order
   entry; `evals/ops_golden.jsonl` = 20-prompt regression gate (20/20).
3. **Ops A/B bench** (`loadtest/ops_bench.py`): realistic ops traffic,
   cache on vs off, every response verified against the entity asked.

## The measured pitch (BENCH.md, P2 section)
On 600 ops requests: **90.3% cache hit rate, 90.1% lower cost, 0 entity
errors**, average latency 2.2 ms cached-path vs 21.0 ms uncached.
Translated: an ops-agent startup paying for every call can cut ~90% of
provider spend on its most repetitive traffic *without* risking the
wrong-order answer — the failure mode that makes teams afraid of caching.

## What a pilot looks like
Point one ops workflow (order-status is the safest first) at the gateway,
run the customer's own golden set through the eval gate, and report hit
rate / cost saved / entity errors weekly from /metrics.

## Update (2026-12-10): the agent layer now exists
The customer-side system has been built as its own repo:
**[supply-chain-ops-agents](https://github.com/guptaishaan03/supply-chain-ops-agents)**
(OpsGraph) — five perceptive ops agents (order processing, delivery
coordination, labor optimisation, ops analyst, shipping Q&A) on a
versioned Context Layer, with a validation layer and human-in-the-loop
queue, running their LLM calls through this gateway. Scenario evals
grade end state (7/7); 11 tests. The pair together is the full P2
story: the agents create exactly the repetitive, entity-heavy traffic
this gateway's entity-guarded cache is measured on.
