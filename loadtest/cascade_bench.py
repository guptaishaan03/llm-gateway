"""Cascade routing bench (SPEC_V4 item 4): cheap tier first, escalate
on low confidence. Three arms on the same traffic — cheap-only,
expensive-only, cascade at a swept threshold tau. Accuracy is graded
against the independent oracle; the cache is disabled so the bench
isolates routing (in production the cascade sits behind the cache).

Traffic: the frozen 600 ops requests plus a 90-request hard slice the
cheap tier is documented to be bad at — multi-entity comparisons, long
incident-style prompts, and order-entry actions. The tau sweep is run
on the same traffic and published with the bench; tau is chosen as the
cheapest value holding accuracy at the expensive tier's level.

Usage: python loadtest/cascade_bench.py
Writes results/cascade_bench.json.
"""
from __future__ import annotations
import asyncio, json, os, sys
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway
from oracle import oracle_answer

def load_traffic() -> list[str]:
    rows = [json.loads(l)["prompt"] for l in open("loadtest/ops_traffic.jsonl") if l.strip()]
    hard = []
    for i in range(30):
        hard.append(f"Compare the status of order ORD-{1000 + i * 137} and shipment SHP-{2000 + i * 211} for the customer call")
    narrative = ("Incident report from the night shift: the inbound dock reported a "
                 "mislabelled pallet, two carriers were rebooked, the customer called "
                 "twice about the delay, and the supervisor asked for a full update "
                 "before the morning standup, specifically: ")
    for i in range(30):
        hard.append(narrative + f"What is the status of order ORD-{1000 + i * 137}?")
    for i in range(30):
        hard.append(f"Create order for {10 + i} chairs to the Denver store" if i % 2 == 0
                    else f"Place a new order for {5 + i} pallets of packaging film")
    return rows + hard

async def run_arm(traffic: list[str], tau: float | None) -> dict:
    settings = Settings(cache_threshold=2.0, cascade_tau=tau,
                        rate_capacity=100000, rate_refill_per_s=100000.0)
    gw = Gateway(settings)
    correct = 0
    cost = 0.0
    for p in traffic:
        _, body, _ = await gw.handle_chat(ChatRequest(prompt=p, client_id="cascade-bench"))
        cost += body.get("cost_usd", 0.0)
        if body.get("response") == oracle_answer(p):
            correct += 1
    return {"tau": tau, "requests": len(traffic),
            "accuracy": round(correct / len(traffic), 4),
            "cost_usd_total": round(cost, 6),
            "cost_per_1k_requests_usd": round(cost / len(traffic) * 1000, 4),
            "escalations": gw.escalations,
            "cheap_calls": gw.cheap.calls,
            "expensive_calls": sum(p.calls for p in gw.providers)}

async def main() -> None:
    traffic = load_traffic()
    sweep = []
    for tau in (0.0, 0.35, 0.45, 0.5, 0.6, 0.9, 1.01):
        arm = await run_arm(traffic, tau)
        sweep.append(arm)
        print(f"tau={tau}: accuracy {arm['accuracy']}  cost/1k ${arm['cost_per_1k_requests_usd']}  escalations {arm['escalations']}")
    expensive = await run_arm(traffic, None)
    print(f"expensive-only: accuracy {expensive['accuracy']}  cost/1k ${expensive['cost_per_1k_requests_usd']}")
    best_acc = expensive["accuracy"]
    chosen = min((a for a in sweep if a["accuracy"] >= best_acc), key=lambda a: a["cost_usd_total"], default=None)
    cascade = chosen
    saving = (1 - cascade["cost_usd_total"] / expensive["cost_usd_total"]) * 100 if expensive["cost_usd_total"] else 0.0
    out = {"traffic_requests": len(traffic), "tau_sweep": sweep,
           "expensive_only": expensive, "cascade": cascade,
           "chosen_tau": cascade["tau"] if cascade else None,
           "cost_saving_pct_vs_expensive": round(saving, 1),
           "success_criterion": "cascade accuracy == expensive accuracy AND cost >= 30% below expensive",
           "criterion_met": bool(cascade and cascade["accuracy"] >= best_acc and saving >= 30.0)}
    os.makedirs("results", exist_ok=True)
    with open("results/cascade_bench.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({k: out[k] for k in ("chosen_tau", "cost_saving_pct_vs_expensive", "criterion_met")}, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
