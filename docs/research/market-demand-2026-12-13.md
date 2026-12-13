# Job-Market Demand Refresh — 2026-12-13

Refresh of the 2026-12-09 gap analysis (980 market JDs: Systems 59%, AI 65.6%,
APIs 26.6%, Eval 21.7%). Every claim below carries its source; confidence is
graded: **hard** = posting-level dataset with disclosed methodology,
**medium** = real dataset, second-hand or narrower corpus, **anecdote** =
curated listings / vendor commentary. Cross-corpus comparisons are
directional, not like-for-like — no source re-ran the original 980-JD
instrument (flagged in §4 of the underlying research notes).

## Skills rising fastest

- **MCP / agent tooling — the cleanest growth signal.** MCP mentions in
  engineering postings at AI-native companies: 1.2% (Jan 2026) → 4% (late
  spring 2026), a tripling in five months, measured as a share. **Hard.**
  Landed, *The State of AI-Native Jobs* (115,348 live postings, 14,849
  companies, snapshot 2026-07-02) — landed.jobs/reports/state-of-ai-native-jobs.
  MCP is named in 20% of AI Engineer postings (InterviewStack, *AI Engineer
  Skills in 2026* — interviewstack.io). Agentic-AI skill mentions in US
  postings rose ~280% in a year (0.06% → 0.23%, ~86k postings; Lightcast via
  Stanford AI Index).
- **Agents** — 20% of all engineering postings in the AI-native index, +10%
  pay premium (Landed, hard); 58% of AI Engineer postings (InterviewStack).
  Dice (Oct 2026, via ML Talent Q4 2026 report — medium): Agentic AI, AI
  Agents, RAG, Responsible AI all 200%+ YoY growth.
- **Evals / observability** — evals in 6.1% of all engineering postings at
  AI-native firms with a +9% premium, diffusing into ordinary roles rather
  than forming a titled profession (only 147 evals-*titled* postings, mostly
  legacy defense T&E). **Hard** (Landed). ≥37% of AI Engineer postings name
  AI evals; 26% name observability (InterviewStack). NYC snapshot 2026-12-13:
  26 of 45 tracked AI employers name evals, 26 name observability, 34 name
  AI agents (aiinnyc.org/ai-skills, medium).
- **Inference / serving — smallest share, fattest premium.** 7.2% of
  engineering postings, **+15% pay premium — the largest of any skill family
  measured**. Fine-tuning: 4% of postings, +13%. **Hard** (Landed). No
  verified market-wide vLLM share exists (only hyper-local counts).
- **RAG** — 45% of AI Engineer postings (InterviewStack); table stakes now,
  growth has moved to what wraps it (agents, evals, MCP). Landed predicts MCP
  mentions will pass retrieval mentions.
- **Kubernetes / systems languages** — steady baseline, not a riser:
  Kubernetes ~16% of AI Engineer postings and 15.5% of all engineering+data
  postings (269,762-posting snapshot, 2026-12-12, AI Nexus Daily). Go 4.6%,
  Rust 4.2% of engineering+data postings; Rust across all live postings:
  0.3% at $220k median (Alion index, Nov 2026) — niche-premium, not volume.
  No source shows Rust/Go among the fastest risers for AI roles.
- **Macro backdrop (Indeed Hiring Lab, 2026-11-18, hard):** postings
  mentioning AI terms doubled in a year — 3.6% (Sep 2025) → 7.2% (Sep 2026),
  7.8% by mid-Nov 2026.

## Movement vs the 2026-12-09 baseline

| Category | Baseline | Current readings | Verdict |
|---|---|---|---|
| APIs | 26.6% | 50% of AI Engineer postings (InterviewStack); 47% per JD unit in our own applied slice | **Baseline looks like an undercount** / narrower corpus |
| Eval | 21.7% | ≥37% of AI Engineer postings (InterviewStack); 6.1% of all engineering postings (Landed) | **Up sharply in AI-titled roles**; spread is a denominator effect |
| AI | 65.6% | Agents alone: 58% of AI Engineer postings; 20% of all engineering postings | **Composition changed**: "AI" has concretised into agents + MCP + evals as separately countable skills |
| Systems | 59% | No comparable current figure; Kubernetes ~16%, flat across corpora | **Movement unconfirmed** — flagged, not estimated |

New since the baseline taxonomy: **MCP deserves its own category** (no
counterpart in the 59/65.6/26.6/21.7 scheme). "Context engineering" exists as
a phrase, not a title (2 titled postings in 115,348).

## The early-career overlay (most decision-relevant)

- **20.8 senior openings per junior opening** at AI-native companies;
  junior + intern roles are 4.6% of levelled postings. Surviving junior
  roles are "seniorized": 40% demand ownership/end-to-end responsibility,
  26.3% mention system design, 20.3% are customer-facing. **Hard** (Landed).
- Indeed: 71% of the increase in US software-development postings was for
  senior roles.
- LinkedIn *Jobs on the Rise 2026*: **AI Engineer #1 in the US**, top skills
  LangChain, RAG, PyTorch — median 3.7 years prior experience for the title
  (via two concordant secondary reports; LinkedIn's own page not read
  directly — flagged).

## New role titles

- **Forward Deployed Engineer — the title story of 2026.** FDE + solutions
  family (5,528 postings) has overtaken AI/ML engineering (2,139) at
  AI-native companies; 7.7% of all open roles there. FDE postings up >1,000%
  Jan–Aug 2026 vs 2025 (Lightcast via Fortune, second-hand). Within 2026 the
  FDE *share* is roughly flat — the explosion was 2024→2026; 2026 is the
  year it became infrastructure.
- **Agent / Agentic Engineer** — 1,046 titled postings, $213k median posted
  comp, "rising fast" (Landed).
- **AI Reliability Engineer** — real and new, verified from primary postings
  (Slalom "Principal, Agentic Reliability Engineer", 2026-10-12; Optiv "Sr.
  AI Reliability Engineer", 2026-11-30; EPAM "Senior AI Reliability
  Engineer", 2026-09-29) — all senior/principal level: a title to grow
  into, not an entry door. No market-wide count exists.
- **AI Evaluation Engineer** — exists at named companies (OpenAI, Apple,
  Scale AI, Distyl) but the title is rarer than the hype; evals is a skill
  wave, not yet a title wave.
- **Dead:** Prompt Engineer — 4 postings in 115,348. Context Engineer — 2.

## Not verified (kept blank rather than filled)

No like-for-like rerun of the 980-JD baseline; no published Ashby/Gem hiring
report found; LinkedIn's Jobs-on-the-Rise page not read at source;
fine-tuning growth rate and vLLM market-wide share have no verified figures;
Dice's 200%+ figures read via a summary, not Dice's release; Systems-category
movement vs 59% has no comparable source.

## Bottom line (synthesis, labelled as such)

The demand centre has moved from "AI skills" generically to a named stack —
**agents + MCP + evals/observability**, with **inference/serving as the
premium specialisation** and **FDE as the volume title that still posts
junior roles**. The junior market didn't shrink so much as seniorize. The
scarce, priced combination (per Landed's candidate advice): one high-volume
family (SWE or FDE) paired with one scarce skill (evals, inference, or
fine-tuning), evidenced by shipped, measured work.
