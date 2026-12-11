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
        print(f"{'PASS' if pk else ('pass^1 only' if p1 else 'FAIL')}  {r['prompt'][:60]!r}")
    n = len(rows)
    return {"items": n, "pass1": round(pass1 / n, 4), "passk": round(passk / n, 4),
            "consistency_failures": inconsistent, "oracle_mismatches": mismatches}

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
        return 0 if ok else 1
    rate = await run_substring_mode(rows)
    print(f"\npass rate: {rate:.2f} (gate {args.gate})")
    return 0 if rate >= args.gate else 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
