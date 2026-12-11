"""Cache-verification bench (SPEC_V4 item 7): seed the cache with
STALE entries for high-stakes prompts (PO status, large inventory) and
correct entries for low-stakes ones, then replay. High-stakes hits are
verified against the provider before serving, so every stale
high-stakes entry must be caught and NO stale answer may be served;
the overhead (extra provider calls) is the priced cost of the feature.

Usage: python loadtest/verify_bench.py
Writes results/verify_bench.json.
"""
from __future__ import annotations
import asyncio, json, os, sys
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway
from oracle import oracle_answer

PO_PROMPTS = [f"What is the status of purchase order PO-{4400 + i * 17}?" for i in range(20)]
INV_PROMPTS = [f"How many units of SKU-{5000 + i * 13} are in stock?" for i in range(20)]
STATUS_PROMPTS = [f"What is the status of order ORD-{1000 + i * 29}?" for i in range(20)]

async def main() -> None:
    gw = Gateway(Settings(rate_capacity=100000, rate_refill_per_s=100000.0))
    # seed: correct answers for status (low-stakes control), STALE for PO/inventory
    for p in STATUS_PROMPTS:
        gw.cache.put(p, oracle_answer(p), "mock-primary")
    for p in PO_PROMPTS + INV_PROMPTS:
        gw.cache.put(p, "STALE: this answer is out of date and wrong.", "mock-primary")
    calls_before = sum(pr.calls for pr in gw.providers)
    served_stale = verified_serves = catches = control_hits = 0
    for p in PO_PROMPTS + INV_PROMPTS + STATUS_PROMPTS:
        _, body, _ = await gw.handle_chat(ChatRequest(prompt=p, client_id="verify-bench"))
        if "STALE" in body.get("response", ""):
            served_stale += 1
        if body.get("verification_catch"):
            catches += 1
        if body.get("cache_verified"):
            verified_serves += 1
        if body.get("cache_hit") and p in STATUS_PROMPTS:
            control_hits += 1
    calls_after = sum(pr.calls for pr in gw.providers)
    hs = len(PO_PROMPTS) + len(INV_PROMPTS)
    out = {"high_stakes_prompts": hs, "control_prompts": len(STATUS_PROMPTS),
           "stale_seeded_high_stakes": hs,
           "verification_catches": catches, "verified_serves": verified_serves,
           "stale_answers_served": served_stale,
           "control_cache_hits": control_hits,
           "verification_provider_calls": calls_after - calls_before,
           "note": "PO status always verifies. Inventory verifies when the cached quantity "
                   "is >= 400 units OR the cached answer does not parse as an inventory answer "
                   "at all (unparseable = untrusted). Seeded stale entries do not parse, so all "
                   "40 high-stakes entries are in verification scope; small-quantity inventory "
                   "hits remain the documented unverified scope."}
    os.makedirs("results", exist_ok=True)
    with open("results/verify_bench.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
