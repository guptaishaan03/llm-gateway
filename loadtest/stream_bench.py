"""Component 4 bench: streaming TTFT vs non-streaming latency.

20 fresh prompts (unique, so every request is a cache miss) through the
mock providers, both paths. The mock's simulated latency is a single
sleep before responding, so the honest expectation is stated up front:
streaming cannot beat a one-shot mock on TTFT by much — its value shows
on real providers that generate token by token. What this bench proves
is the gateway's own overhead on the streaming path (TTFT vs the
provider's first-chunk time) and that totals stay comparable.

    python loadtest/stream_bench.py   ->  results/stream_bench.json
"""
import asyncio, json, statistics, sys, time
sys.path.insert(0, "src")
from gateway.config import Settings  # noqa: E402
from gateway.main import ChatRequest, Gateway  # noqa: E402

PROMPTS = [f"What is the status of order ORD-{7000 + i}? (bench {i})"
           for i in range(20)]


async def main():
    # bench-only: lift the per-client bucket so 40 rapid requests measure
    # the streaming path, not the rate limiter. One gateway PER ARM: the
    # semantic cache would otherwise (correctly) serve the second arm's
    # near-identical prompt from the first arm's answers — the first cut
    # of this bench measured exactly that bug (sub-ms "streams").
    settings = Settings(rate_capacity=1000, rate_refill_per_s=1000.0)
    gw_full, gw_stream = Gateway(settings), Gateway(settings)
    rows = []
    for p in PROMPTS:
        t0 = time.perf_counter()
        status, body, _ = await gw_full.handle_chat(ChatRequest(prompt=p, client_id="bench"))
        full_ms = (time.perf_counter() - t0) * 1000
        assert status == 200, body
        t0 = time.perf_counter()
        ttft = None
        async for ev in gw_stream.handle_chat_stream(ChatRequest(prompt=p, client_id="bench")):
            if ev["event"] == "token" and ttft is None:
                ttft = (time.perf_counter() - t0) * 1000
        total_ms = (time.perf_counter() - t0) * 1000
        assert ttft is not None, "stream arm produced no tokens"
        rows.append({"full_ms": round(full_ms, 2), "ttft_ms": round(ttft, 2),
                     "stream_total_ms": round(total_ms, 2)})
    out = {
        "n": len(rows),
        "nonstream_latency_ms_mean": round(statistics.mean(r["full_ms"] for r in rows), 2),
        "stream_ttft_ms_mean": round(statistics.mean(r["ttft_ms"] for r in rows), 2),
        "stream_total_ms_mean": round(statistics.mean(r["stream_total_ms"] for r in rows), 2),
        "note": "Mock provider sleeps once then responds; streaming overhead is the "
                "gateway's chunking path only. Real token-by-token providers are "
                "where TTFT wins; the Groq path chunks gateway-side (see BENCH.md).",
        "rows": rows,
    }
    with open("results/stream_bench.json", "w") as f:
        json.dump(out, f, indent=1)
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    asyncio.run(main())
