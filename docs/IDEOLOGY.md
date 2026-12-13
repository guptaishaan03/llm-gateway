# Building ideology for this project

Adopted 2026-12-13 (Ishaan's standing instruction for all his projects).
Canonical source: `~/workspace/custom-skills/project_building_ideology/SKILL.md`,
from Yuheng Qi's LinkedIn post about his TikTok intern Lingxiao Han —
independently built a multi-agent system engineers adopted, then
self-taught algo trading to $10,493 profit in 11 days
(https://lnkd.in/p/gXM_ketb). Every build session in this repo follows it.

## The five rules, as they bind this repo

1. **Own it end to end.** Design and build the whole gateway; don't stop
   at the part that's already known.
2. **Adoption is the bar.** A feature counts when someone would actually
   run it: the OpsGraph agents call through this gateway, the MCP tools
   drive it, a real provider (Groq) sits behind the chain. A bench nobody
   can reproduce is not done.
3. **Teach yourself the unfamiliar domain.** First pass is learning —
   papers, production postmortems, the customer's own writing — then
   build. (This is how the Pedestal research base and the 25-paper set
   came first, code second.)
4. **Prove value with honest numbers, method attached.** Every headline
   claim traces to a run in `results/` or BENCH.md with its command.
   Null results are published (the intent partition stayed off because
   the measured number was 0 — twice). A claim without its method is
   unfinished.
5. **Operate a level above your own.** Specs before builds (SPEC_V3/V4),
   decision + failure logs in ARCHITECTURE.md, failure cases handled and
   priced (verify-then-serve publishes its own cost), repo left
   senior-grade.

Before starting a feature, ask: **who will use this, and what number
will prove it worked?**
