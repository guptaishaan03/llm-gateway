"""P2 bench: realistic supply-chain ops traffic, cache ON vs cache OFF.

Traffic model (built from the Pedestal/Modern Industrials workflow shape):
order-status, shipment-tracking, ETA, inventory, and PO-status questions
over a small pool of live entities, asked in several paraphrases, the way
ops teams and their agents actually repeat them all day. Each request is
also *verified*: the response must name the entity that was asked about —
a cache hit for the wrong entity counts as an entity error, not a hit.

Cache OFF is the same gateway with the similarity threshold set above 1.0
(cache can never hit), i.e. the naive every-call-pays-full-price baseline.

Usage: python loadtest/ops_bench.py [--requests 600]
Writes results/ops_bench.json.
"""
from __future__ import annotations
import argparse, asyncio, json, os, random, sys, time
sys.path.insert(0, "src")
from gateway.config import Settings
from gateway.entities import entity_signature
from gateway.main import ChatRequest, Gateway

TEMPLATES = [
    "What is the status of order {e}?",
    "What is the status of order {e} please?",
    "Where is order {e} right now?",
    "Track shipment {e}, where is it?",
    "What is the status of shipment {e}?",
    "When will {e} arrive? What is the delivery ETA?",
    "How many units of {e} are in stock?",
    "Check inventory availability for {e}",
    "Is purchase order {e} approved? What is its status?",
]
ENTITIES = ([f"ORD-{1000+i*137}" for i in range(8)] +
            [f"SHP-{2000+i*211}" for i in range(6)] +
            [f"SKU-{5000+i*173}" for i in range(6)] +
            [f"PO-{4000+i*149}" for i in range(4)])

def applicable(entity: str) -> list[str]:
    kind = entity.split("-")[0]
    if kind == "ORD":
        return [TEMPLATES[i] for i in (0, 1, 2, 5)]
    if kind == "SHP":
        return [TEMPLATES[i] for i in (3, 4, 5)]
    if kind == "SKU":
        return [TEMPLATES[i] for i in (6, 7)]
    return [TEMPLATES[8]]

def build_traffic(n: int, seed: int = 42) -> list[str]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        e = rng.choice(ENTITIES)
        out.append(rng.choice(applicable(e)).format(e=e))
    return out

async def run_arm(traffic: list[str], cache_on: bool) -> dict:
    settings = Settings(cache_threshold=0.82 if cache_on else 2.0,
                        rate_capacity=100000, rate_refill_per_s=100000.0)
    gw = Gateway(settings)
    entity_errors = 0
    lat = []
    for prompt in traffic:
        t0 = time.perf_counter()
        status, body, _ = await gw.handle_chat(ChatRequest(prompt=prompt, client_id="ops-bench"))
        lat.append((time.perf_counter() - t0) * 1000)
        sig = entity_signature(prompt)
        if status != 200:
            entity_errors += 1
        elif sig and sig[0] not in body.get("response", ""):
            entity_errors += 1
    m = gw.telemetry.summary()
    return {
        "cache": "on" if cache_on else "off",
        "requests": len(traffic),
        "provider_calls": sum(p.calls for p in gw.providers),
        "cache_hits": m["cache_hits"],
        "cache_hit_rate": gw.cache.stats()["hit_rate"],
        "entity_errors": entity_errors,
        "cost_usd_total": m["cost_usd_total"],
        "cost_per_1k_requests_usd": round(m["cost_usd_total"] / len(traffic) * 1000, 4),
        "avg_latency_ms": round(sum(lat) / len(lat), 2),
    }

async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=int, default=600)
    args = ap.parse_args()
    traffic = build_traffic(args.requests)
    on = await run_arm(traffic, True)
    off = await run_arm(traffic, False)
    saving = (1 - on["cost_usd_total"] / off["cost_usd_total"]) * 100 if off["cost_usd_total"] else 0.0
    out = {"traffic_requests": args.requests, "cache_on": on, "cache_off": off,
           "cost_saving_pct": round(saving, 1),
           "provider_call_reduction_pct": round((1 - on["provider_calls"] / off["provider_calls"]) * 100, 1) if off["provider_calls"] else 0.0}
    os.makedirs("results", exist_ok=True)
    with open("results/ops_bench.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
