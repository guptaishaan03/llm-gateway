"""Live smoke for component 3: three real prompts through GroqProvider.

Run manually (spends 3 requests of the free-tier daily quota):
    python loadtest/groq_smoke.py
Writes results/groq_smoke.json. Not part of CI — CI uses the injected
runner in tests/test_groq_provider.py.
"""
import asyncio, json, sys, time
sys.path.insert(0, "src")
from gateway.providers import GroqProvider  # noqa: E402

PROMPTS = [
    "What is the status of order ORD-1001? Answer in one short sentence.",
    "What does WMS stand for? Answer in one short sentence.",
    "Name one benefit of semantic caching for LLM gateways, in one sentence.",
]


async def main():
    p = GroqProvider()
    rows = []
    for prompt in PROMPTS:
        t0 = time.perf_counter()
        r = await p.complete(prompt)
        rows.append({"prompt": prompt, "provider": r.provider,
                     "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                     "answer_prefix": r.text[:160]})
        print(f"[{r.latency_ms:7.1f} ms] {r.text[:100]}")
    out = {"model": p.model, "calls": p.calls, "failures": p.failures,
           "results": rows}
    with open("results/groq_smoke.json", "w") as f:
        json.dump(out, f, indent=1)
    print("wrote results/groq_smoke.json")


if __name__ == "__main__":
    asyncio.run(main())
