"""Load test: hammer a running gateway and report client-observed numbers.

Usage: python loadtest/load_test.py --url http://127.0.0.1:8000 \
         --requests 300 --concurrency 20 --repeat-ratio 0.5
Half the traffic (repeat-ratio) reuses a small prompt pool so the semantic
cache is exercised the way real agent traffic (highly repetitive) hits it.
Writes results/loadtest.json and prints p50/p95/p99, throughput, errors.
"""
from __future__ import annotations
import argparse, asyncio, json, statistics, time
import httpx

POOL = [
    "What is the capital of France?",
    "What is the capital of Japan?",
    "What is 2 + 2?",
    "At what temperature does water boil?",
    "Explain photosynthesis briefly",
]

async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--requests", type=int, default=300)
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--repeat-ratio", type=float, default=0.5)
    args = ap.parse_args()

    lat: list[float] = []
    errors = 0
    cache_hits = 0
    sem = asyncio.Semaphore(args.concurrency)

    async def one(client: httpx.AsyncClient, i: int):
        nonlocal errors, cache_hits
        if i % max(1, int(1 / max(args.repeat_ratio, 0.01))) != 0 or args.repeat_ratio == 0:
            prompt = f"unique load prompt {i} about distributed systems number {i}"
        else:
            prompt = POOL[i % len(POOL)]
        async with sem:
            t0 = time.perf_counter()
            try:
                r = await client.post(f"{args.url}/v1/chat",
                                      json={"prompt": prompt, "client_id": f"load-{i % 50}"},
                                      timeout=30)
                lat.append((time.perf_counter() - t0) * 1000)
                if r.status_code != 200:
                    errors += 1
                elif r.json().get("cache_hit"):
                    cache_hits += 1
            except Exception:
                errors += 1

    start = time.perf_counter()
    async with httpx.AsyncClient(trust_env=False) as client:
        await asyncio.gather(*[one(client, i) for i in range(args.requests)])
        m = (await client.get(f"{args.url}/metrics")).json()
    wall = time.perf_counter() - start

    def pct(p):
        s = sorted(lat)
        return round(s[min(len(s) - 1, int((p / 100) * (len(s) - 1)))], 2) if s else 0.0

    out = {
        "requests": args.requests, "concurrency": args.concurrency,
        "wall_s": round(wall, 2), "throughput_rps": round(args.requests / wall, 1),
        "errors": errors, "client_cache_hits": cache_hits,
        "latency_ms_client": {"p50": pct(50), "p95": pct(95), "p99": pct(99)},
        "server_metrics": m,
    }
    import os
    os.makedirs("results", exist_ok=True)
    with open("results/loadtest.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
