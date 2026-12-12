"""P2 bench v2: realistic ops traffic, three cache arms, negative hits.

Traffic (frozen in loadtest/ops_traffic.jsonl, seed 42, 600 requests):
order-status, shipment-tracking, ETA, inventory, and PO-status questions
over a small pool of live entities, in several paraphrases — the way ops
agents repeat them all day.

Arms (SPEC_V3 §5.1):
- off:       threshold 2.0 — cache can never hit (the pays-full-price baseline)
- unguarded: threshold 0.82, entity_guard=False — the GPTCache-equivalent
             control arm; exists only to measure what the guard prevents
- guarded:   threshold 0.82, entity_guard=True — production behaviour

Every response is oracle-graded (evals/oracle.py). A cache hit whose
response is not the oracle answer for the asked prompt is a NEGATIVE
HIT, classified NH-entity (served answer belongs to another entity) or
NH-intent (same entity, wrong question type), and reported per entity
type. Usage: python loadtest/ops_bench.py [--requests 600]
Writes results/ops_bench.json.
"""
from __future__ import annotations
import argparse, asyncio, json, os, sys, time
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.config import Settings
from gateway.entities import entity_signature
from gateway.intents import intent_of
from gateway.main import ChatRequest, Gateway
from oracle import oracle_answer

def load_traffic(n: int) -> list[str]:
    path = os.path.join(os.path.dirname(__file__), "ops_traffic.jsonl")
    rows = [json.loads(l)["prompt"] for l in open(path) if l.strip()]
    return rows[:n]

def entity_type(prompt: str) -> str:
    sig = entity_signature(prompt)
    return sig[0].split("-")[0] if sig else "none"

async def run_arm(traffic: list[str], arm: str) -> dict:
    if arm == "off":
        settings = Settings(cache_threshold=2.0, rate_capacity=100000, rate_refill_per_s=100000.0)
    elif arm == "unguarded":
        settings = Settings(cache_threshold=0.82, entity_guard=False,
                            rate_capacity=100000, rate_refill_per_s=100000.0)
    else:
        settings = Settings(cache_threshold=0.82, entity_guard=True,
                            rate_capacity=100000, rate_refill_per_s=100000.0)
    gw = Gateway(settings)
    nh_entity, nh_intent = {}, {}
    hits = 0
    oracle_mismatches = 0
    lat = []
    for prompt in traffic:
        t0 = time.perf_counter()
        status, body, _ = await gw.handle_chat(ChatRequest(prompt=prompt, client_id="ops-bench"))
        lat.append((time.perf_counter() - t0) * 1000)
        response = body.get("response", "")
        expected = oracle_answer(prompt)
        etype = entity_type(prompt)
        if body.get("cache_hit"):
            hits += 1
            if expected is not None and response != expected:
                served_sig = entity_signature(response)
                if served_sig != entity_signature(prompt):
                    nh_entity[etype] = nh_entity.get(etype, 0) + 1
                else:
                    nh_intent[etype] = nh_intent.get(etype, 0) + 1
        else:
            if expected is not None and status == 200 and response != expected:
                oracle_mismatches += 1
    m = gw.telemetry.summary()
    nh_total = sum(nh_entity.values()) + sum(nh_intent.values())
    return {
        "cache": arm,
        "requests": len(traffic),
        "provider_calls": sum(p.calls for p in gw.providers),
        "cache_hits": hits,
        "cache_hit_rate": gw.cache.stats()["hit_rate"],
        "negative_hits": nh_total,
        "negative_hit_rate": round(nh_total / hits, 4) if hits else 0.0,
        "nh_entity_by_type": nh_entity,
        "nh_intent_by_type": nh_intent,
        "nh_entity_total": sum(nh_entity.values()),
        "nh_intent_total": sum(nh_intent.values()),
        "oracle_mismatches": oracle_mismatches,
        "entity_errors": nh_total,   # back-compat: v1 field name
        "cost_usd_total": m["cost_usd_total"],
        "cost_per_1k_requests_usd": round(m["cost_usd_total"] / len(traffic) * 1000, 4),
        "avg_latency_ms": round(sum(lat) / len(lat), 2),
    }

async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=int, default=600)
    args = ap.parse_args()
    traffic = load_traffic(args.requests)
    off = await run_arm(traffic, "off")
    unguarded = await run_arm(traffic, "unguarded")
    guarded = await run_arm(traffic, "guarded")
    saving = (1 - guarded["cost_usd_total"] / off["cost_usd_total"]) * 100 if off["cost_usd_total"] else 0.0
    out = {"traffic_requests": len(traffic),
           "cache_on": guarded, "cache_off": off, "cache_unguarded": unguarded,
           "guard_effect": {
               "negative_hits_prevented": unguarded["negative_hits"] - guarded["negative_hits"],
               "nh_entity_prevented": unguarded["nh_entity_total"] - guarded["nh_entity_total"],
               "nh_intent_prevented": unguarded["nh_intent_total"] - guarded["nh_intent_total"]},
           "cost_saving_pct": round(saving, 1),
           "provider_call_reduction_pct": round((1 - guarded["provider_calls"] / off["provider_calls"]) * 100, 1) if off["provider_calls"] else 0.0}
    os.makedirs("results", exist_ok=True)
    import os as _os
    with open(_os.environ.get("OPS_BENCH_OUT", "results/ops_bench.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
