"""Persistence bench (component 2): does the durable cache cost
anything, and does it actually survive a restart mid-traffic?

Arms on the first 300 frozen ops requests:
- memory: the v1-v4 in-process cache.
- sqlite: GW_CACHE_DB-backed cache.
- sqlite+restart: 150 requests, the Gateway is DISCARDED and rebuilt
  on the same DB file (a process restart), then the remaining 150 —
  if persistence works, the second half's hit rate continues from the
  first half's entries instead of starting cold.

Usage: python loadtest/persistence_bench.py
Writes results/persistence_bench.json.
"""
from __future__ import annotations
import asyncio, json, os, sys, tempfile, time
sys.path.insert(0, "src")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway

BIG = dict(rate_capacity=100000, rate_refill_per_s=100000.0)

async def run(gw: Gateway, prompts: list[str]) -> dict:
    t0 = time.perf_counter()
    for p in prompts:
        await gw.handle_chat(ChatRequest(prompt=p, client_id="persist-bench"))
    wall = time.perf_counter() - t0
    st = gw.cache.stats()
    return {"requests": len(prompts), "hits": st["hits"], "hit_rate": st["hit_rate"],
            "avg_latency_ms": round(wall / len(prompts) * 1000, 2)}

async def main() -> None:
    prompts = [json.loads(l)["prompt"] for l in open("loadtest/ops_traffic.jsonl")][:300]
    out = {}
    out["memory"] = await run(Gateway(Settings(**BIG)), prompts)
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "cache.db")
        out["sqlite"] = await run(Gateway(Settings(cache_db_path=db, **BIG)), prompts)
        db2 = os.path.join(td, "cache2.db")
        first = await run(Gateway(Settings(cache_db_path=db2, **BIG)), prompts[:150])
        second = await run(Gateway(Settings(cache_db_path=db2, **BIG)), prompts[150:])
        out["sqlite_restart"] = {"first_half": first, "second_half_after_restart": second,
                                 "entries_after_restart": second["hits"]}
    os.makedirs("results", exist_ok=True)
    with open("results/persistence_bench.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
