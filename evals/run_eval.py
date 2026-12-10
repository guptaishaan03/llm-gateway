"""Eval harness: golden-set regression gate for the gateway.

Runs every golden prompt through the gateway (in-process, mock providers)
and checks the expected substring. Exit code 1 if pass rate drops below the
gate — wire this into CI so a change that degrades answer quality fails the
build (Huyen, Designing ML Systems ch.7 — offline evaluation gates deploys).
Usage: python evals/run_eval.py [--gate 1.0]
"""
from __future__ import annotations
import argparse, asyncio, json, sys
sys.path.insert(0, "src")
from gateway.main import ChatRequest, Gateway

async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", type=float, default=1.0)
    ap.add_argument("--golden", default="evals/golden.jsonl")
    args = ap.parse_args()
    gw = Gateway()
    rows = [json.loads(l) for l in open(args.golden) if l.strip()]
    passed = 0
    for r in rows:
        status, body, _ = await gw.handle_chat(ChatRequest(prompt=r["prompt"]))
        ok = status == 200 and r["expect_contains"] in body.get("response", "")
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {r['prompt'][:60]!r}")
    rate = passed / len(rows) if rows else 0.0
    print(f"\npass rate: {passed}/{len(rows)} = {rate:.2f} (gate {args.gate})")
    return 0 if rate >= args.gate else 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
