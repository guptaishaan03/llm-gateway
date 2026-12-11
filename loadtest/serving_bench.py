"""Serving benches (SPEC_V4 items 5 and 6).

GOODPUT: mixed workload (80% short ops lookups, 20% long document
prompts) at rising concurrency, cache off so the serving path is what
is measured. The serving configuration is FIXED for this bench (depth
shedding, queue cap 32 — the v1-v3 configuration) so the table does
not drift when production defaults change; the shedding A/B below is
where policies are compared. Reported as goodput — requests completed within the SLO
per second — next to raw throughput. SLOs fixed by SPEC_V4 §6 before
this bench existed: short <= 500 ms, long <= 2 s end to end. Caveat,
stated in BENCH.md: mock providers simulate constant generation time,
so this measures the gateway's queueing/concurrency goodput, not
provider-side head-of-line blocking.

SHEDDING A/B: identical overload (240 concurrent, unique prompts) under
the two policies — depth (queue cap 32, the v1-v3 default) vs delay
(CoDel-style sojourn target 200 ms / interval 100 ms, depth cap raised
so delay is the operative limit). Headline: served-within-SLO count;
the winner becomes the default policy.

Usage: python loadtest/serving_bench.py
Writes results/serving_bench.json.
"""
from __future__ import annotations
import asyncio, json, os, statistics, sys, time
sys.path.insert(0, "src")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway

BIG = dict(rate_capacity=100000, rate_refill_per_s=100000.0, cache_threshold=2.0)
LONG = ("Carrier incident dossier. " + " ".join(
    f"Event {i}: dock scan recorded, exception noted, customer notified by email."
    for i in range(60)) + " Question: what is the status of order ORD-1001?")

async def burst(gw: Gateway, prompts: list[str]) -> list[tuple[int, float, bool]]:
    async def one(p: str, is_long: bool):
        t0 = time.perf_counter()
        status, body, _ = await gw.handle_chat(ChatRequest(prompt=p, client_id="serving-bench"))
        ms = (time.perf_counter() - t0) * 1000
        slo = 2000.0 if is_long else 500.0
        return status, ms, status == 200 and ms <= slo
    return await asyncio.gather(*(one(p, p.startswith("Carrier incident")) for p in prompts))

def summarise(results, wall_s: float) -> dict:
    served = [ms for st, ms, _ in results if st == 200]
    within = sum(1 for _, _, ok in results if ok)
    return {"requests": len(results), "served_200": len(served),
            "rejected_503": sum(1 for st, _, _ in results if st == 503),
            "within_slo": within,
            "goodput_per_s": round(within / wall_s, 1),
            "throughput_per_s": round(len(served) / wall_s, 1),
            "served_p95_ms": round(statistics.quantiles(served, n=100)[94], 1) if len(served) >= 20 else None}

async def goodput() -> dict:
    levels = {}
    for conc in (10, 30, 60, 120):
        gw = Gateway(Settings(**BIG, shed_policy="depth", queue_max_waiting=32))
        prompts = []
        for i in range(240):
            if i % 5 == 4:
                prompts.append(LONG.replace("ORD-1001", f"ORD-{3000 + i}"))
            else:
                prompts.append(f"What is the status of order ORD-{3000 + i}?")
        sem = asyncio.Semaphore(conc)
        async def gated(p):
            async with sem:
                t0 = time.perf_counter()
                status, body, _ = await gw.handle_chat(ChatRequest(prompt=p, client_id="serving-bench"))
                ms = (time.perf_counter() - t0) * 1000
                slo = 2000.0 if p.startswith("Carrier incident") else 500.0
                return status, ms, status == 200 and ms <= slo
        t0 = time.perf_counter()
        results = await asyncio.gather(*(gated(p) for p in prompts))
        levels[str(conc)] = summarise(list(results), time.perf_counter() - t0)
        print("goodput @conc", conc, levels[str(conc)])
    return levels

async def shed_ab() -> dict:
    prompts = [f"What is the status of order ORD-{20000 + i}?" for i in range(240)]
    arms = {}
    for name, extra in (("depth", dict(queue_max_waiting=32, shed_policy="depth")),
                        ("delay", dict(queue_max_waiting=1000, shed_policy="delay"))):
        gw = Gateway(Settings(**{**BIG, **extra}))
        t0 = time.perf_counter()
        results = await burst(gw, prompts)
        arms[name] = summarise(list(results), time.perf_counter() - t0)
        arms[name]["shed_delay_count"] = gw.shed_delay_count
        print("shed arm", name, arms[name])
    winner = max(arms, key=lambda k: arms[k]["within_slo"])
    return {"arms": arms, "winner_on_served_within_slo": winner,
            "slo_ms_short": 500}

async def main() -> None:
    out = {"goodput": await goodput(), "shedding_ab": await shed_ab()}
    os.makedirs("results", exist_ok=True)
    with open("results/serving_bench.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({"shedding_winner": out["shedding_ab"]["winner_on_served_within_slo"]}, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
