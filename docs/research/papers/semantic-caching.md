# Semantic Caching for LLMs — Research Paper Cluster (1)

Scope: semantic *response* caching for LLMs (embed the prompt, retrieve a stored response for a semantically similar prompt above a similarity threshold) as implemented in llm-gateway's entity-guarded semantic cache. Every paper below was double-verified: title, authors, and year were confirmed on two independent sources, listed per entry.

Verification notes:
- CacheBlend (Yao et al., arXiv:2405.16444) was considered and **excluded**: it is KV-cache fusion for RAG inputs, not semantic response caching, so it does not inform this cache's hit/miss design.
- A secondary blog incorrectly cites GPTCache as arXiv:2311.04934; that ID is actually "Prompt Cache: Modular Attention Reuse for Low-Latency Inference" (Gim et al.). GPTCache has no arXiv version — its canonical record is the ACL Anthology entry below.

---

## 1. GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings

- **Authors:** Bang Fu, Di Feng
- **Year:** 2023
- **Venue:** Proceedings of the 3rd Workshop for Natural Language Processing Open Source Software (NLP-OSS 2023), pages 212–218, Association for Computational Linguistics
- **source1_url:** https://aclanthology.org/2023.nlposs-1.24/
- **source2_url:** https://aitanyan.com/wiki/sources/gptcache-2023/
- **key_idea:** The reference modular semantic-cache architecture: adapter, pre-processor, embedding generator, cache manager (scalar + vector store, LRU/FIFO eviction), similarity evaluator, and post-processor; a hit returns the stored response with no LLM call or tokens. It explicitly measures "negative hits" — at a 0.7 cosine threshold, 876 hits on 1,000 paraphrase queries included 39 wrong ones.
- **how_it_helps_our_goal:** This is the baseline architecture our gateway mirrors, so its false/negative-hit rate is the number our entity guard must beat: in supply-chain ops, a paraphrase that changes only the order/shipment ID is exactly GPTCache's failure mode. Our eval gate should report negative hits separately (per entity type: ORD/SHP/PO/SKU/INV/TRK), not just hit rate, and our bench should reproduce its hit-latency vs. provider-latency comparison shape.

## 2. MeanCache: User-Centric Semantic Caching for LLM Web Services

- **Authors:** Waris Gill, Mohamed Elidrisi, Pallavi Kalapatapu, Ammar Ahmed, Ali Anwar, Muhammad Ali Gulzar
- **Year:** 2025 (arXiv first submitted 2024; published version is IPDPS 2025)
- **Venue:** 2025 IEEE 39th International Parallel and Distributed Processing Symposium (IPDPS 2025), pages 1298–1310
- **source1_url:** https://arxiv.org/abs/2403.02694v2
- **source2_url:** https://experts.umn.edu/en/publications/meancache-user-centric-semantic-caching-for-llm-web-services/
- **key_idea:** A user-centric semantic cache that trains its query-similarity model with federated learning, compresses embeddings with PCA (83% less storage, 11% faster decisions), searches for an optimal cosine threshold, and stores a context chain per query so follow-up/contextual queries are not matched to standalone ones — yielding ~17% higher F-score and ~20% higher precision than the GPTCache baseline.
- **how_it_helps_our_goal:** Two direct design lessons: (1) threshold choice should be *searched and reported as precision/F-score on hit-miss decisions*, which is how our 20-prompt ops eval gate should justify its threshold rather than asserting one; (2) context chains are an analogue of our entity signature — extra structured context attached to each entry to prevent false hits. For multi-tenant ops startups, its per-user cache partitioning also supports our per-entity/per-tenant isolation story.

## 3. SCALM: Towards Semantic Caching for Automated Chat Services with Large Language Models

- **Authors:** Jiaxing Li, Chi Xu, Feng Wang, Isaac M von Riedemann, Cong Zhang, Jiangchuan Liu
- **Year:** 2024
- **Venue:** IEEE/ACM 32nd International Symposium on Quality of Service (IWQoS 2024); arXiv:2406.00025
- **source1_url:** https://arxiv.org/html/2406.00025v1
- **source2_url:** https://opac.ub.lmu.de/PrimoRecord/cdi_arxiv_primary_2406_00025?sid=189509246&lng=en
- **key_idea:** First analysis of semantic caching on real human-to-LLM traffic (LMSYS and MOSS): queries cluster into recurring semantic patterns, so SCALM hierarchically clusters queries, ranks patterns by expected token savings, selectively caches high-value patterns, and evicts by pattern rank rather than plain recency — +63% relative hit ratio and +77% relative token savings vs. GPTCache.
- **how_it_helps_our_goal:** Directly challenges our plain LRU eviction: ops traffic is pattern-heavy (status checks, ETA queries, exception lookups per entity type), so eviction/TTL policy should be evaluated per semantic pattern and weighted by token savings, not just hit count. Our bench should therefore report token/cost savings per entity-pattern cluster, and a pattern-aware eviction variant is a concrete A/B candidate against the current LRU baseline.

## 4. vCache: Verified Semantic Prompt Caching

- **Authors:** Luis Gaspar Schroeder, Aditya Desai, Alejandro Cuadron, Kyle Chu, Shu Liu, Mark Zhao, Stephan Krusche, Alfons Kemper, Matei Zaharia, Joseph E. Gonzalez
- **Year:** 2025 (arXiv:2502.03771; accepted at ICLR 2026)
- **Venue:** ICLR 2026 (arXiv preprint 2025)
- **source1_url:** https://arxiv.org/abs/2502.03771
- **source2_url:** https://proceedings.iclr.cc/paper_files/paper/2026/hash/9559cd2116de7a8f5672eac3fcd232cc-Abstract-Conference.html
- **key_idea:** A single static similarity threshold gives no correctness guarantee: the optimal threshold varies per cached entry (roughly 0.71–1.0) and correct vs. incorrect hit similarity distributions overlap heavily. vCache learns a per-entry threshold online against a user-set maximum error rate δ, reaching up to 12.5× higher hit rates and 26× lower error rates than static-threshold baselines, and releases dedicated semantic-cache benchmarks.
- **how_it_helps_our_goal:** This is the strongest argument for evolving our single global threshold toward per-entity-type (or per-entry) thresholds with an explicit error budget — for ops answers, a wrong shipment status is a correctness failure, not a quality dip, so an eval gate framed as "hit rate subject to δ error" is the right contract to offer startups. Its released benchmarks also give a template for extending our 20-prompt ops eval with hit-rate-vs-error Pareto reporting instead of a single threshold point.

## 5. GPT Semantic Cache: Reducing LLM Costs and Latency via Semantic Embedding Caching

- **Authors:** Sajal Regmi, Chetan Phakami Pun
- **Year:** 2024
- **Venue:** arXiv preprint arXiv:2411.05276 (no conference venue)
- **source1_url:** https://arxiv.org/abs/2411.05276
- **source2_url:** https://arxiv.science/abs/2411.05276
- **key_idea:** A minimal Redis-backed semantic cache: query embeddings stored in-memory, ANN (HNSW) search, cosine similarity at a 0.8 threshold; on 2,000 test queries against 8,000 cached pairs it reports 61.6–68.8% hit rates by category and >97% positive (correct) hits in the abstract's summary. Notably, one test category is order-and-shipping queries, at a 68.8% hit rate.
- **how_it_helps_our_goal:** The closest published analogue to our P2 workload — it shows high raw hit rates are achievable on order/shipping phrasing, which is precisely where unguarded similarity is most dangerous because IDs differ while wording barely does. Use its category-wise reporting as a bench template (hit rate + positive-hit rate per ops category), and treat its numbers as the unguarded ceiling our entity-guarded cache should approach on hit rate while holding entity errors at zero.
