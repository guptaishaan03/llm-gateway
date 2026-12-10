# Research Cluster (4): Queueing, Backpressure, Load Shedding & Rate Limiting for Online Services

Papers grounding llm-gateway's overload design: a bounded queue with fast 503
backpressure (overload bench: queue saturates first — 41 fast 503s, 0 provider
errors at concurrency 60) plus per-client token-bucket rate limiting.

Every paper below was double-verified: title, authors, and year confirmed on
two independent sources (URLs copied verbatim from search results).

---

## 1. The Tail at Scale

- **Title:** The Tail at Scale
- **Authors:** Jeffrey Dean, Luiz André Barroso
- **Year:** 2013
- **Venue:** Communications of the ACM, Vol. 56 No. 2, Pages 74–80 (DOI: 10.1145/2408776.2408794)
- **source1_url:** https://cseweb.ucsd.edu/classes/sp18/cse291-c/post/schedule/p74-dean.pdf
- **source2_url:** https://www.rose-hulman.edu/class/cs/csse576/papers/The%20Tail%20at%20Scale%20_%20February%202013%20_%20Communications%20of%20the%20ACM.htm
- **key_idea:** Latency variability (queueing, shared resources, daemons) is amplified by fan-out: a component that is slow 1% of the time makes most large fan-out requests slow, so services must be built tail-tolerant rather than average-optimised. Queueing delay is named as a first-class source of that tail.
- **how_it_helps_our_goal:** Justifies judging the gateway on p95/p99, not means — the existing bench already reports client p50/p95, and this paper is the citation for why the overload bench must show the tail does not explode before the 503s start. For P2 ops traffic (order/shipment lookups), a request stuck behind a queue is a stale answer, so shedding early protects the tail for admitted requests.

## 2. SEDA: An Architecture for Well-Conditioned, Scalable Internet Services

- **Title:** SEDA: An Architecture for Well-Conditioned, Scalable Internet Services
- **Authors:** Matt Welsh, David Culler, Eric Brewer
- **Year:** 2001
- **Venue:** Proceedings of the Eighteenth Symposium on Operating Systems Principles (SOSP-18 / SOSP '01), Chateau Lake Louise, Canada, October 21–24, 2001
- **source1_url:** https://people.eecs.berkeley.edu/~brewer/papers/SEDA-sosp.pdf
- **source2_url:** https://cs.uwaterloo.ca/~brecht/courses/854-Scalable-Systems-Software-2011/Possible-Readings/web/seda-sosp-2001.pdf
- **key_idea:** Build services as stages connected by explicit, bounded queues, each stage with a dynamic resource controller (thread-pool sizing, batching, adaptive load shedding) that keeps it in its operating regime when demand exceeds capacity. A "well-conditioned" service degrades gracefully instead of collapsing under overload.
- **how_it_helps_our_goal:** This is the direct architectural ancestor of the gateway's bounded queue + 503 design: the queue bound is a per-stage admission decision, not an accident. It gives the eval a target property — under the concurrency-60 overload bench, admitted P2 ops requests should keep bounded latency while excess requests are shed, exactly the graceful-degradation behaviour SEDA defines. Breakwater (below) uses SEDA as a baseline and shows its slow recovery, which motivates keeping our shedding fast and simple.

## 3. Controlling Queue Delay (CoDel)

- **Title:** Controlling Queue Delay
- **Authors:** Kathleen Nichols, Van Jacobson
- **Year:** 2012
- **Venue:** ACM Queue 10(5) (also Communications of the ACM); CoDel later standardised as RFC 8289
- **source1_url:** https://queue.acm.org/doi/10.1145/2208917.2209336
- **source2_url:** https://dataTracker.ietf.org/doc/html/draft-nichols-tsvwg-codel-00
- **key_idea:** Queue length is the wrong overload signal; packet sojourn time (time spent waiting in the queue) is the right one. CoDel is a "no-knobs" active queue management algorithm that tracks the local minimum sojourn time and drops only when a standing ("bad") queue persists, distinguishing harmful standing queues from harmless bursts.
- **how_it_helps_our_goal:** Adjacent in domain (network routers, not LLM requests) but directly transferable as a signal choice: a future gateway improvement is to shed on queue-wait time rather than queue depth alone, since provider latency varies per request and a fixed depth means very different waits. It also warns against over-tuning — the current design's small number of knobs (queue bound, token-bucket rate) matches CoDel's parameterless philosophy, and the overload bench can test a wait-time threshold variant head-to-head.

## 4. Overload Control for Scaling WeChat Microservices (DAGOR)

- **Title:** Overload Control for Scaling WeChat Microservices
- **Authors:** Hao Zhou, Ming Chen, Qian Lin, Yong Wang, Xiaobin She, Sifan Liu, Rui Gu, Beng Chin Ooi, Junfeng Yang
- **Year:** 2018
- **Venue:** SoCC '18: ACM Symposium on Cloud Computing, October 11–13, 2018, Carlsbad, CA, USA (arXiv:1806.04075; DOI: 10.1145/3267809.3267823)
- **source1_url:** https://arxiv.org/abs/1806.04075
- **source2_url:** http://www.cs.columbia.edu/~junfeng/papers/dagor-socc18.pdf
- **key_idea:** DAGOR, in production in WeChat's backend (3,000+ services, 20,000+ machines) for five years: each microservice detects overload locally from the average waiting time of requests in its pending queue and adaptively sheds load by consistent business + user priority, so high-priority work keeps succeeding and shedding is fair across users.
- **how_it_helps_our_goal:** The strongest production evidence that queue-wait-based, priority-aware shedding works at scale — and a concrete upgrade path for the gateway: today all shed requests get the same 503, but P2 ops traffic has natural priorities (a live shipment-tracking query vs. a batch report), so DAGOR supports adding priority tiers to the token bucket / queue admission and testing in the ops eval whether high-priority entity queries survive overload. Its fairness mechanism (hashed user priority) maps directly onto our per-client rate limiting fairness question.

## 5. Overload Control for µs-Scale RPCs with Breakwater

- **Title:** Overload Control for µs-Scale RPCs with Breakwater
- **Authors:** Inho Cho, Ahmed Saeed, Joshua Fried, Seo Jin Park, Mohammad Alizadeh, Adam Belay
- **Year:** 2020
- **Venue:** 14th USENIX Symposium on Operating Systems Design and Implementation (OSDI '20), November 4–6, 2020, pages 299–314
- **source1_url:** http://www.abelay.me/data/breakwater_osdi20.pdf
- **source2_url:** https://dl.acm.org/doi/abs/10.5555/3488766.3488783
- **key_idea:** Server-driven admission control: the server issues credits to clients based on server-side queueing delay, clients may only send when they hold credits, and delay-based active queue management drops burst excess. At a sudden 1.4× capacity spike it converges in under 20 ms with no congestion collapse, vs. 500 ms for DAGOR and 1.58 s for SEDA.
- **how_it_helps_our_goal:** Breakwater is the credit-based analogue of our token bucket — it validates tokens/credits as the admission mechanism and queueing delay as the control signal, and it supplies the bench methodology to copy: spike demand to a fixed multiple of capacity and measure time-to-stable-goodput and whether collapse occurs. For the gateway, that becomes an overload-bench variant (e.g. 1.4× the concurrency-20 operating point) checking that fast 503s keep provider errors at 0 and goodput for admitted P2 ops requests stays flat during the spike. Adjacency note: it targets µs-scale RPCs where dropping is nearly as costly as serving; our provider calls are far slower, so shedding is cheaper for us and its conclusions transfer conservatively.

---

## Verification notes

- All five papers confirmed on two independent sources each (publisher/proceedings or author-hosted paper PDF plus arXiv, ACM DL, IETF, or a second institution's copy), agreeing on title, authors, and year.
- No candidate had to be dropped for failing verification. Google SRE overload/load-shedding writing was deliberately excluded per the brief (book/blog material, not a paper); Maglev was excluded as a load balancer only adjacent to this cluster.
