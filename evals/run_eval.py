"""Eval harness v2: golden-set regression gate for the gateway.

Two grading modes, never mixed in one pass rate (SPEC_V3 §5.2):
- Items WITH a `grade` block (the ops set) are graded against the
  independent oracle's end state, and reported as pass^1 and
  pass^k-paraphrase: an item passes pass^k only if its canonical prompt
  AND all k-1 paraphrase variants grade correct. A separate cache-off
  pass compares fresh provider answers with the oracle — any divergence
  is an ORACLE_MISMATCH and fails the gate loudly (D-V3-3).
- Items WITHOUT a grade block (the generic set) keep v1 substring
  grading, gated by --gate.

Usage:
  python evals/run_eval.py [--gate 1.0]                                   # generic set
  python evals/run_eval.py --golden evals/ops_golden.jsonl \
      --trials 4 --gate-pass1 1.0 --gate-passk 1.0                        # ops set
"""
from __future__ import annotations
import argparse, asyncio, json, sys
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway
from oracle import grade, oracle_answer

async def ask(gw: Gateway, prompt: str) -> str:
    _, body, _ = await gw.handle_chat(ChatRequest(prompt=prompt))
    return body.get("response", "")

_BIG = dict(rate_capacity=100000, rate_refill_per_s=100000.0)

async def run_oracle_mode(rows: list[dict], trials: int) -> dict:
    gw = Gateway(Settings(**_BIG))  # production cache behaviour; rate limits are not what this gate measures
    fresh = Gateway(Settings(cache_threshold=2.0, **_BIG))  # for oracle-mismatch check
    mismatches = 0
    pass1 = passk = inconsistent = 0
    per_item = []
    for r in rows:
        prompts = [r["prompt"]] + r.get("variants", [])[:trials - 1]
        # oracle agreement is checked on the canonical prompt, cache off
        fresh_answer = await ask(fresh, r["prompt"])
        if oracle_answer(r["prompt"]) is not None and fresh_answer != oracle_answer(r["prompt"]):
            mismatches += 1
            print(f"ORACLE_MISMATCH  {r['prompt'][:60]!r}")
        results = []
        for p in prompts:
            ok, _ = grade(p, await ask(gw, p))
            results.append(ok)
        p1, pk = results[0], all(results)
        pass1 += p1; passk += pk
        inconsistent += (p1 and not pk)
        per_item.append({"prompt": r["prompt"], "intent": r["grade"]["intent"],
                         "pass1": p1, "passk": pk})
        print(f"{'PASS' if pk else ('pass^1 only' if p1 else 'FAIL')}  {r['prompt'][:60]!r}")
    n = len(rows)
    return {"items": n, "pass1": round(pass1 / n, 4), "passk": round(passk / n, 4),
            "consistency_failures": inconsistent, "oracle_mismatches": mismatches,
            "per_item": per_item}

def weighted_report(per_item: list[dict], traffic_path: str, seed: int = 1234,
                    resamples: int = 1000) -> dict:
    """Production-weighted pass^1/pass^k with bootstrap CIs (SPEC_V4 §4).
    The mix is COUNTED from the frozen traffic file by intent. Items in
    strata the traffic never produces get weight 0 in the weighted score
    (they remain covered by the unweighted gate); the weighted number
    answers 'how does the gate score on traffic shaped like ours?'"""
    import collections, random
    from gateway.intents import intent_of
    counts = collections.Counter()
    total = 0
    for line in open(traffic_path):
        counts[intent_of(json.loads(line)["prompt"])] += 1
        total += 1
    mix = {k: v / total for k, v in counts.items()}
    strata = collections.Counter(i["intent"] for i in per_item)
    for i in per_item:
        i["weight"] = mix.get(i["intent"], 0.0) / strata[i["intent"]] if strata[i["intent"]] else 0.0
    wsum = sum(i["weight"] for i in per_item) or 1.0
    def wscore(key, items):
        return sum(i["weight"] * (1.0 if i[key] else 0.0) for i in items) / (sum(i["weight"] for i in items) or 1.0)
    rng = random.Random(seed)
    boot = []
    for _ in range(resamples):
        sample = [per_item[rng.randrange(len(per_item))] for _ in per_item]
        boot.append(wscore("passk", sample))
    boot.sort()
    return {"traffic_mix": {k: round(v, 4) for k, v in sorted(mix.items())},
            "weighted_pass1": round(wscore("pass1", per_item), 4),
            "weighted_passk": round(wscore("passk", per_item), 4),
            "passk_ci95": [round(boot[int(0.025 * resamples)], 4), round(boot[int(0.975 * resamples)], 4)],
            "resamples": resamples, "seed": seed}

async def run_substring_mode(rows: list[dict]) -> float:
    gw = Gateway(Settings(**_BIG))
    passed = 0
    for r in rows:
        resp = await ask(gw, r["prompt"])
        ok = r["expect_contains"] in resp
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {r['prompt'][:60]!r}")
    return passed / len(rows) if rows else 0.0

async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", type=float, default=1.0, help="substring-mode gate")
    ap.add_argument("--golden", default="evals/golden.jsonl")
    ap.add_argument("--trials", type=int, default=4)
    ap.add_argument("--gate-pass1", type=float, default=1.0)
    ap.add_argument("--gate-passk", type=float, default=1.0)
    ap.add_argument("--weighted", action="store_true", help="production-weighted report + CI gate")
    ap.add_argument("--gate-weighted-lb", type=float, default=0.99)
    args = ap.parse_args()
    rows = [json.loads(l) for l in open(args.golden) if l.strip()]
    if rows and "grade" in rows[0]:
        out = await run_oracle_mode(rows, args.trials)
        print(f"\npass^1: {out['pass1']} (gate {args.gate_pass1})  "
              f"pass^{args.trials} (paraphrase): {out['passk']} (gate {args.gate_passk})  "
              f"consistency failures: {out['consistency_failures']}  "
              f"ORACLE_MISMATCH: {out['oracle_mismatches']}")
        ok = (out["pass1"] >= args.gate_pass1 and out["passk"] >= args.gate_passk
              and out["oracle_mismatches"] == 0)
        if args.weighted:
            rep = weighted_report(out["per_item"], "loadtest/ops_traffic.jsonl")
            rep["unweighted"] = {"pass1": out["pass1"], "passk": out["passk"]}
            import os
            os.makedirs("results", exist_ok=True)
            with open("results/eval_weighted.json", "w") as f:
                json.dump(rep, f, indent=2)
            print(f"weighted pass^1: {rep['weighted_pass1']}  weighted pass^k: {rep['weighted_passk']}  "
                  f"95% CI {rep['passk_ci95']} (lower-bound gate {args.gate_weighted_lb})")
            print(f"traffic mix (counted): {rep['traffic_mix']}")
            ok = ok and rep["passk_ci95"][0] >= args.gate_weighted_lb
        return 0 if ok else 1
    rate = await run_substring_mode(rows)
    print(f"\npass rate: {rate:.2f} (gate {args.gate})")
    return 0 if rate >= args.gate else 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
