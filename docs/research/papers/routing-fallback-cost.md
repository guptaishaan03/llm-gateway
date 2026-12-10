# Research cluster (3) — LLM routing, fallback & cost optimisation

Project: `llm-gateway` — provider fallback + circuit breaker, per-request
cost telemetry, entity-guarded semantic cache, serving supply-chain
ops-agent startups (P2 goal, see `docs/P2_SUPPLY_CHAIN.md`).

Verification rule applied: every paper below was confirmed for title,
authors, and year on **two independent sources** (arXiv abstract page
plus a publisher / proceedings / independent index page). URLs are
copied verbatim from the verification sources. Papers that could not
be double-verified, or that failed the relevance test, were replaced —
see the note at the end.

---

## 1. FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance

- **Authors:** Lingjiao Chen, Matei Zaharia, James Zou
- **Year:** 2023
- **Venue:** arXiv preprint arXiv:2305.05176
- **source1_url:** https://arxiv.org/abs/2305.05176v1
- **source2_url:** https://www.researchgate.net/publication/370633900_FrugalGPT_How_to_Use_Large_Language_Models_While_Reducing_Cost_and_Improving_Performance
- **key_idea:** Three cost strategies — prompt adaptation, LLM approximation, and LLM cascade. The cascade learns an ordered list of APIs plus a generation-scoring function and acceptance thresholds, escalating to a pricier model only when the cheap answer scores as unreliable; it matched the best single LLM at up to 98% lower cost.
- **how_it_helps_our_goal:** This is the blueprint for upgrading our static fallback chain into a *learned* cascade: order providers cheap-to-expensive per ops task type, score the first answer, and escalate only on low score. Bench implication: add a cascade variant to `loadtest/ops_bench.py` and report cost saved at fixed entity-answer accuracy, not just cache hit rate. Eval implication: the scorer must be entity-aware — a fluent answer about the wrong ORD/SHP id must score as failure, consistent with the entity-guarded cache.

## 2. RouteLLM: Learning to Route LLMs with Preference Data

- **Authors:** Isaac Ong, Amjad Almahairi, Vincent Wu, Wei-Lin Chiang, Tianhao Wu, Joseph E. Gonzalez, M Waleed Kadous, Ion Stoica
- **Year:** 2024
- **Venue:** ICLR 2025 (arXiv:2406.18665, 2024)
- **source1_url:** https://arxiv.org/abs/2406.18665
- **source2_url:** https://proceedings.iclr.cc/paper_files/paper/2025/file/5503a7c69d48a2f86fc00b3dc09de686-Paper-Conference.pdf
- **key_idea:** Pre-generation binary routing between a strong and a weak model, trained from human preference data (Chatbot Arena) with augmentation (golden labels, LLM judge). Routers cut cost by over 2x at ~95% of the strong model's quality and transfer to unseen model pairs.
- **how_it_helps_our_goal:** Gives the gateway a routing layer *before* any provider call: classify an ops request (e.g. routine status/ETA lookup vs. exception handling / order-entry reasoning) and send only the hard slice to the premium provider. Design implication: log per-request routing decisions in the existing cost telemetry so a router can be trained from our own ops traffic and operator preference labels. Eval implication: adopt its cost-at-95%-of-premium-quality target as an explicit gateway SLO in the ops eval gate.

## 3. Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing

- **Authors:** Dujian Ding, Ankur Mallick, Chi Wang, Robert Sim, Subhabrata Mukherjee, Victor Ruhle, Laks V. S. Lakshmanan, Ahmed Awadallah
- **Year:** 2024
- **Venue:** ICLR 2024
- **source1_url:** https://arxiv.org/html/2404.14618v1
- **source2_url:** https://proceedings.iclr.cc/paper_files/paper/2024/hash/b47d93c99fa22ac0b377578af0a1f63a-Abstract-Conference.html
- **key_idea:** A lightweight router predicts the *quality gap* between a small and a large model for each query, using probabilistic labels that account for LLM output randomness. A single threshold, tunable at test time, trades quality for cost; it made up to 40% fewer large-model calls with no quality drop.
- **how_it_helps_our_goal:** The test-time tunable threshold maps directly onto per-tenant / per-workflow policy in the gateway: a shipper at carrier cut-off can dial quality up, a bulk status poller can dial cost down, without redeploying a router. Design implication: expose the routing threshold as gateway config alongside the circuit breaker, and record it in telemetry. Caution it surfaces for P2: routing gains collapse when the cheap model is far weaker — so provider pairs must be benched per ops task, not assumed interchangeable.

## 4. AutoMix: Automatically Mixing Language Models

- **Authors:** Pranjal Aggarwal, Aman Madaan, Ankit Anand, Srividya Pranavi Potharaju, Swaroop Mishra, Pei Zhou, Aditya Gupta, Dheeraj Rajagopal, Karthik Kappaganthu, Yiming Yang, Shyam Upadhyay, Manaal Faruqui, Mausam
- **Year:** 2024
- **Venue:** NeurIPS 2024 (38th Conference on Neural Information Processing Systems; arXiv:2310.12963, 2023)
- **source1_url:** https://arxiv.org/abs/2310.12963
- **source2_url:** http://papers.neurips.cc/paper_files/paper/2024/file/ecda225cb187b40ea8edc1f46b03ffda-Paper-Conference.pdf
- **key_idea:** Black-box cascade with no logits or extra trained scorer: the small model generates, then *self-verifies* its answer few-shot; because that verification is noisy, a POMDP router decides whether to escalate. It beat FrugalGPT and Hybrid LLM baselines, cutting cost by over 50% at comparable performance, and introduces an incremental-benefit-per-cost metric.
- **how_it_helps_our_goal:** Fits our provider-API reality — we only have black-box access, so self-verification is deployable where a trained scorer is not. For ops agents, verification can be grounded, not just self-reported: check the answer's entity ids and fields against the ERP/TMS response before accepting it. Bench implication: adopt its incremental benefit per unit cost as a second bench metric next to raw cost saving, so an escalation is only kept if the quality gain per dollar beats random routing.

## 5. EcoAssistant: Using LLM Assistant More Affordably and Accurately

- **Authors:** Jieyu Zhang, Ranjay Krishna, Ahmed H. Awadallah, Chi Wang
- **Year:** 2023
- **Venue:** arXiv preprint arXiv:2310.03046
- **source1_url:** https://arxiv.org/html/2310.03046
- **source2_url:** https://microsoft.github.io/autogen/0.2/blog/tags/cost-effectiveness/
- **key_idea:** A training-free assistant hierarchy for code/API-driven queries: try the cheapest assistant first, back off to stronger, expensive ones only on failure, and retrieve past *successful* query–solution pairs as demonstrations for new queries. It surpassed a GPT-4-only assistant by 10 success-rate points at under 50% of GPT-4's cost.
- **how_it_helps_our_goal:** Closest analogue to ops-agent traffic in the set: its queries are live API lookups (places, weather, stock), like our order / shipment / inventory lookups. Its solution-demonstration store is the natural complement to our entity-guarded cache — cache the *successful resolution pattern* per entity type, not just the answer, so a cheap model succeeds next time instead of escalating. Design implication: on fallback success, write the winning provider + prompt pattern to telemetry/store; on failure, escalate the hierarchy — the same loop our circuit breaker already half-implements for outages, extended to quality failures.

---

## Replacement note

- **LLM-Blender (considered, replaced by EcoAssistant):** Bibliographically real and double-checkable (arXiv:2306.02561; ACL 2023 proceedings), but rejected on relevance, not verification. Blender calls *all* candidate LLMs and then ranks/fuses their outputs — it raises per-request cost and latency, the opposite of this cluster's routing/fallback/cost question and of the gateway's cost-telemetry goal. EcoAssistant was substituted because its cheap-to-expensive hierarchy and success-reuse mechanism speak directly to fallback design for API-driven ops queries.
- No other starting-point paper failed double-verification: FrugalGPT, RouteLLM, Hybrid LLM, and AutoMix each confirmed on arXiv plus an independent proceedings/index source as listed above.
