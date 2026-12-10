# Research Cluster (5): LLM Agent Reliability, Evaluation & Ops / Supply-Chain Agents

Project context: `llm-gateway` — an LLM gateway with an eval harness as a CI regression gate (golden sets, including a 20-prompt supply-chain ops set, 20/20), serving supply-chain ops-agent startups (P2 goal: Pedestal AI / Modern Industrials lane — agents doing order entry, delivery coordination, and shipping support inside ERP/TMS/WMS).

Verification method: every paper below was confirmed on TWO independent sources — title, authors, and year checked on both the arXiv abstract page AND a publisher / conference proceedings page (or, for InvAgent, an independent paper listing). Only papers passing both checks are listed.

---

## 1. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains

- **Title:** τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains
- **Authors:** Shunyu Yao, Noah Shinn, Pedram Razavi, Karthik Narasimhan
- **Year:** 2024 (arXiv, submitted 17 Jun 2024); published ICLR 2025
- **Venue:** ICLR 2025 (arXiv:2406.12045)
- **source1_url:** https://arxiv.org/abs/2406.12045
- **source2_url:** https://proceedings.iclr.cc/paper_files/paper/2025/file/1b126cc38b8638e07bef37e7b2bb72bf-Paper-Conference.pdf
- **key_idea:** Benchmarks agents on dynamic conversations with an LM-simulated user, domain API tools, and written policy rules, grading by comparing final database state to the annotated goal state. Its pass^k metric measures reliability — succeeding on all k repeated trials — and even GPT-4o succeeds on <50% of tasks and is highly inconsistent (pass^8 < 25% in retail).
- **how_it_helps_our_goal:** This is the closest published analogue to our ops use case: retail order tasks (cancel/modify/exchange/return) graded on end-state, not wording. It argues our 20-prompt ops golden set should (a) grade the resulting order/shipment state, not just text match, and (b) add a pass^k-style consistency check in CI — run each ops prompt multiple times and gate on all-trials-pass, since a single 20/20 run can hide τ-bench-style flakiness.

## 2. TheAgentCompany: Benchmarking LLM Agents on Consequential Real World Tasks

- **Title:** TheAgentCompany: Benchmarking LLM Agents on Consequential Real World Tasks
- **Authors:** Frank F. Xu, Yufan Song, Boxuan Li, Yuxuan Tang, Kritanjali Jain, Mengxue Bao, Zora Z. Wang, Xuhui Zhou, Zhitong Guo, Murong Cao, Mingyang Yang, Hao Yang Lu, Amaad Martin, Zhe Su, Leander Maben, Raj Mehta, Wayne Chi, Lawrence Jang, Yiqing Xie, Shuyan Zhou, Graham Neubig
- **Year:** 2024 (arXiv, submitted 18 Dec 2024); published NeurIPS 2025
- **Venue:** NeurIPS 2025, Datasets and Benchmarks Track (arXiv:2412.14161)
- **source1_url:** https://arxiv.org/abs/2412.14161v3
- **source2_url:** https://papers.neurips.cc/paper_files/paper/2025/file/0d744742f6fac4d1134c019b7cef3c8a-Paper-Datasets_and_Benchmarks_Track.pdf
- **key_idea:** A self-hosted simulated company (GitLab, ownCloud, Plane, RocketChat, simulated colleagues) with 175 long-horizon professional tasks scored by checkpoints with partial credit. The best agent completes only ~30% of tasks autonomously; simpler tasks are automatable, long-horizon multi-system work is not.
- **how_it_helps_our_goal:** Models the real shape of ops-agent work — one task spanning several systems plus messages to coworkers — which single-prompt evals miss. For the gateway it motivates checkpoint/partial-credit scoring for multi-step ops flows (e.g. order entry → inventory check → carrier booking) and reporting steps + cost per task alongside pass/fail, so a regression that makes agents slower or pricier is caught by the gate, not just a wrong answer.

## 3. AgentBench: Evaluating LLMs as Agents

- **Title:** AgentBench: Evaluating LLMs as Agents
- **Authors:** Xiao Liu, Hao Yu, Hanchen Zhang, Yifan Xu, Xuanyu Lei, Hanyu Lai, Yu Gu, Hangliang Ding, Kaiwen Men, Kejuan Yang, Shudan Zhang, Xiang Deng, Aohan Zeng, Zhengxiao Du, Chenhui Zhang, Sheng Shen, Tianjun Zhang, Yu Su, Huan Sun, Minlie Huang, Yuxiao Dong, Jie Tang
- **Year:** 2023 (arXiv, submitted 7 Aug 2023); published ICLR 2024
- **Venue:** ICLR 2024 (arXiv:2308.03688)
- **source1_url:** https://arxiv.org/abs/2308.03688?context=cs.LG
- **source2_url:** https://iclr.cc/virtual/2024/poster/17388
- **key_idea:** First systematic multi-environment agent benchmark: 8 interactive environments (operating system, database, knowledge graph, games, household, web shopping/browsing) tested across 29 LLMs. Top commercial models act as agents far better than open models ≤70B, and the dominant failure causes are poor long-term reasoning, decision-making, and instruction following.
- **how_it_helps_our_goal:** Its database and web-shopping environments are the direct ancestors of ERP/WMS-style tool work, and its failure taxonomy is a ready-made labeling scheme for our eval failures. Implication for the gateway: tag every ops-golden-set failure as reasoning / decision / instruction-following, and keep per-environment (per-workflow: ORD, SHP, INV) scores separate — an aggregate 20/20-style score would hide a model that is strong on order lookup but weak on multi-step shipping decisions, which matters when routing/fallback picks a provider per workflow.

## 4. SWE-bench: Can Language Models Resolve Real-World GitHub Issues?

- **Title:** SWE-bench: Can Language Models Resolve Real-World GitHub Issues?
- **Authors:** Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, Karthik Narasimhan
- **Year:** 2023 (arXiv, submitted 10 Oct 2023); published ICLR 2024
- **Venue:** ICLR 2024 (arXiv:2310.06770)
- **source1_url:** https://arxiv.org/abs/2310.06770v2
- **source2_url:** https://proceedings.iclr.cc/paper_files/paper/2024/file/edac78c3e300629acfe6cbe9ca88fb84-Paper-Conference.pdf
- **key_idea:** Execution-based evaluation on 2,294 real GitHub issues from 12 Python repos: a patch counts only if fail-to-pass tests now pass and pass-to-pass tests still pass. At publication the best model (Claude 2) resolved only 1.96%, showing realistic, verifiable tasks are far harder than synthetic benchmarks suggest.
- **how_it_helps_our_goal:** The design template for a trustworthy CI gate: golden tasks drawn from real work, scored by an executable end-state check, with an explicit no-regression set (pass-to-pass) alongside the fix set (fail-to-pass). For llm-gateway that means our ops eval should keep a frozen regression subset that must never break when prompts, cache, or provider routing change — and should be refreshed with new real ops tasks over time, as SWE-bench is, rather than staying a static 20 prompts.

## 5. InvAgent: A Large Language Model based Multi-Agent System for Inventory Management in Supply Chains

- **Title:** InvAgent: A Large Language Model based Multi-Agent System for Inventory Management in Supply Chains
- **Authors:** Yinzhu Quan, Zefang Liu
- **Year:** 2024 (arXiv, submitted 16 Jul 2024; v2 revised 31 Jan 2025)
- **Venue:** arXiv preprint (arXiv:2407.11384); presented at the AAAI 2025 Workshop on Advancing LLM-Based Multi-Agent Collaboration (WMAC), per the independent Agent Atlas listing
- **source1_url:** https://arxiv.org/abs/2407.11384
- **source2_url:** https://www.alphaxiv.org/abs/2407.11384
- **key_idea:** One zero-shot LLM agent per supply-chain stage (retailer, wholesaler, distributor, manufacturer) plus a user-proxy orchestrator, each deciding order quantities from a structured state/demand/downstream-order prompt with chain-of-thought explanations. Across five demand scenarios it beats simple heuristics, rivals trained multi-agent RL on variable demand, and needs no training — but human-crafted strategy hints help on complex (e.g. seasonal) demand.
- **how_it_helps_our_goal:** The only paper here that is natively supply-chain: it shows the exact prompt anatomy (state snapshot, demand description, downstream order, strategy tip) and entity separation our P2 ops responder and its entity-guarded cache should mirror — one agent/context per stage and per entity (ORD/SHP/PO/SKU/INV), never shared across stages. Its five demand scenarios (constant, variable, larger-variance, seasonal, normal) are a ready template for stress variants of our 20-prompt ops set, so the eval gate tests robustness to demand-pattern shifts, not just the happy path.

---

### Verification notes

- No starting-point paper had to be replaced: SWE-bench, τ-bench, AgentBench, TheAgentCompany, and InvAgent all passed double verification (arXiv + ICLR/NeurIPS proceedings, ICLR virtual poster page, or alphaXiv independent listing).
- WebArena was considered but not needed — the five above already cover agent eval design (SWE-bench, AgentBench), reliability/consistency (τ-bench), consequential workplace tasks (TheAgentCompany), and supply-chain agents specifically (InvAgent), which is a tighter fit for the P2 ops goal than a web-navigation benchmark.
- Year convention: first arXiv submission year is given, with the conference publication year stated alongside where it differs (τ-bench and TheAgentCompany both appeared in 2025 proceedings from 2024 preprints).
