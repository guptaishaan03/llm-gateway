# Research Cluster (2): LLM Serving & Inference Systems

Papers grounding llm-gateway's queueing/concurrency design and bench methodology.
Each paper was double-verified: title, authors, and year confirmed on two independent
sources (URLs below, copied verbatim from the sources consulted on 2026-12-09).

---

## 1. Orca: A Distributed Serving System for Transformer-Based Generative Models

- **Title:** Orca: A Distributed Serving System for Transformer-Based Generative Models
- **Authors:** Gyeong-In Yu, Joo Seong Jeong, Geon-Woo Kim, Soojeong Kim, Byung-Gon Chun
- **Year:** 2022
- **Venue:** 16th USENIX Symposium on Operating Systems Design and Implementation (OSDI '22)
- **source1_url:** https://www.usenix.org/conference/osdi22/presentation/yu
- **source2_url:** https://www.asabook.cc/en/papers/orca/
- **key_idea:** Iteration-level scheduling (now called continuous batching) schedules the engine one iteration at a time, so finished requests leave and waiting requests join immediately instead of waiting for a whole batch. Selective batching batches only the operations that can be batched across requests of different lengths, yielding 36.9x throughput over FasterTransformer at the same latency on GPT-3 175B.
- **how_it_helps_our_goal:** This is the canonical argument against request-level, run-to-completion admission — the exact failure mode a gateway queue must avoid when ops-agent requests have wildly different lengths. It justifies llm-gateway admitting/releasing work at fine granularity and reporting throughput *at a stated latency*, not throughput alone, in BENCH.md. For P2 supply-chain ops traffic (short tracking lookups mixed with long document prompts), it predicts head-of-line effects the bench should deliberately reproduce.

## 2. Efficient Memory Management for Large Language Model Serving with PagedAttention (vLLM)

- **Title:** Efficient Memory Management for Large Language Model Serving with PagedAttention
- **Authors:** Woosuk Kwon, Zhuohan Li, Siyuan Zhuang, Ying Sheng, Lianmin Zheng, Cody Hao Yu, Joseph E. Gonzalez, Hao Zhang, Ion Stoica
- **Year:** 2023
- **Venue:** ACM SIGOPS 29th Symposium on Operating Systems Principles (SOSP '23)
- **source1_url:** https://arxiv.org/abs/2309.06180
- **source2_url:** https://par.nsf.gov/servlets/purl/10552442
- **key_idea:** PagedAttention borrows OS virtual-memory paging for the KV cache: cache is stored in fixed-size, non-contiguous blocks, eliminating most fragmentation and enabling block sharing across requests. The resulting vLLM system improves throughput 2-4x over FasterTransformer and Orca at the same latency, with larger gains for longer sequences.
- **how_it_helps_our_goal:** It shows serving capacity is often bounded by a *wasted-resource* problem, not raw provider speed — the same logic behind llm-gateway's entity-guarded semantic cache, which removes redundant provider calls instead of paying for them. Its evaluation style (sustainable request rate at matched latency, on realistic traces such as ShareGPT) is a template for our cache ON/OFF bench: report hit rate and cost saving at matched latency, and segment results by sequence/request length, since gains concentrate there.

## 3. Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve

- **Title:** Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve
- **Authors:** Amey Agrawal, Nitin Kedia, Ashish Panwar, Jayashree Mohan, Nipun Kwatra, Bhargav S. Gulavani, Alexey Tumanov, Ramachandran Ramjee
- **Year:** 2024
- **Venue:** 18th USENIX Symposium on Operating Systems Design and Implementation (OSDI '24); arXiv:2403.02310 (submitted 4 Mar 2024)
- **source1_url:** http://arxiv.org/abs/2403.02310v1
- **source2_url:** https://www.usenix.org/system/files/osdi24-agrawal.pdf
- **key_idea:** Prefill (compute-heavy) and decode (low-utilisation) iterations interfere when batched, forcing a throughput-vs-tail-latency tradeoff. Sarathi-Serve splits prefills into near-equal chunks (chunked-prefills) and builds stall-free schedules that admit new requests without pausing ongoing decodes, reaching 2.6x higher serving capacity for Mistral-7B on one A100 versus vLLM under tail-latency constraints.
- **how_it_helps_our_goal:** It gives llm-gateway a principled reason to bound the work admitted per scheduling step: a single large ops prompt must not stall many small in-flight ops requests, which is the gateway-level analogue of a generation stall. For the bench, it argues for reporting p99 / time-between-token-style tail metrics alongside p50/p95 as load rises, and for defining serving capacity as the max rate that still meets a stated tail-latency SLO — the honest way to present our overload/backpressure numbers.

## 4. DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving

- **Title:** DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving
- **Authors:** Yinmin Zhong, Shengyu Liu, Junda Chen, Jianbo Hu, Yibo Zhu, Xuanzhe Liu, Xin Jin, Hao Zhang
- **Year:** 2024
- **Venue:** 18th USENIX Symposium on Operating Systems Design and Implementation (OSDI '24); arXiv:2401.09670 (submitted 18 Jan 2024)
- **source1_url:** https://arxiv.org/abs/2401.09670?context=cs.DC
- **source2_url:** https://www.usenix.org/system/files/osdi24-zhong-yinmin.pdf
- **key_idea:** Colocating prefill and decode couples their resource allocation and makes them interfere, so DistServe assigns the two phases to different GPUs and co-optimises allocation/parallelism per phase against TTFT and TPOT requirements. It optimises *goodput* — the maximum request rate served within both latency constraints — serving up to 7.4x more requests (v3 figures) than state-of-the-art systems while keeping >90% of requests within SLO.
- **how_it_helps_our_goal:** Goodput is the metric llm-gateway should headline instead of raw throughput: for supply-chain ops agents, a fast answer that misses the client's latency SLO is not useful work. Adopting a goodput-style definition (requests/sec within stated p95/SLO, with SLO-attainment percentage) makes the published load-test numbers defensible and comparable. Its phase-separation argument also supports keeping cache-hit (cheap, fast) and cache-miss/provider (slow, variable) paths separately measured and separately capacity-planned in telemetry.

## 5. Fast Distributed Inference Serving for Large Language Models (FastServe)

- **Title:** Fast Distributed Inference Serving for Large Language Models
- **Authors:** Bingyang Wu, Yinmin Zhong, Zili Zhang, Shengyu Liu, Fangyue Liu, Yuanhang Sun, Gang Huang, Xuanzhe Liu, Xin Jin
- **Year:** 2023
- **Venue:** arXiv:2305.05920 (submitted 10 May 2023; v3 revised 25 Sep 2024) — preprint, no conference venue claimed on the arXiv record
- **source1_url:** https://arxiv.org/abs/2305.05920
- **source2_url:** https://explore.openaire.eu/search/publication?pid=10.48550%2FarXiv.2305.05920
- **key_idea:** Run-to-completion serving suffers head-of-line blocking, so FastServe preempts at the granularity of each output token using a skip-join Multi-Level Feedback Queue scheduler that uses known input length to place a new job in the right queue, plus proactive offloading of intermediate state between GPU and host memory. Against vLLM it reports up to 31.4x / 17.9x throughput under the same average / tail latency requirements.
- **how_it_helps_our_goal:** This is the most direct queueing-theory grounding for llm-gateway's bounded queue: MLFQ-style demotion prevents long ops jobs from starving short ones, and skip-join shows how to use a cheap known signal (input length) at admission time. For our design, the analogue is using request class / entity type and prompt size at enqueue time to order the bounded queue, and shedding load (503 backpressure) by class rather than blind FIFO when the queue saturates. Its job-completion-time (average and tail) framing also supports reporting both mean and tail latency per client in cost/latency telemetry.
