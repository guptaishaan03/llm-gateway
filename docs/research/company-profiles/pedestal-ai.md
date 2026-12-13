# Company Blog Profile — Pedestal AI

- **company:** Pedestal AI
- **what_they_build:** AI agents for supply-chain, logistics, manufacturing and retail operations that run on top of a customer's existing ERP, TMS, WMS and email, instead of replacing them. A shared "Context Layer / Logistics Graph" (their "value framework") holds versioned business definitions, rules and expert knowledge, and off-the-shelf agents (their "Logistics Coworker") execute multi-step ops workflows end-to-end, bringing in a human when something is unusual.
- **funding_known:** not stated on blog (none of the 4 engineering-blog posts read mentions funding. The $4.7M seed led by Eclipse is stated in Pedestal's separate launch announcement on PR Newswire, published 2026-11-17 — that is an announcement page, not a blog post: https://www.prnewswire.com/news-releases/pedestal-ai-emerges-from-stealth-to-bring-ai-agents-into-real-world-supply-chain-and-logistics-operations-302941966.html)

- **blog_url:** https://www.pedestal.ai/engineering
- **posts_read:**
  - {title: "Product Managing the System Around Your Agents", date: "not displayed on the blog page as fetched (author Jake Moses; his personal site cross-lists this post under Jul 21, 2026)", url: "https://www.pedestal.ai/engineering/product-managing-the-system-around-your-agents"}
  - {title: "Beyond Alerts: Using AI to Continuously Improve Production Systems", date: "not displayed on the blog page as fetched (author Jake Moses; his personal site cross-lists this post under Jul 17, 2026)", url: "https://www.pedestal.ai/engineering/beyond-alerts-using-ai-to-continuously-improve-production-systems"}
  - {title: "The Value Framework in Perceptive agents", date: "not displayed on the blog page as fetched (Part 2 of the Pedestal AI Knowledge Series, by Prem Ranga)", url: "https://www.pedestal.ai/engineering/the-value-framework-in-perceptive-agents"}
  - {title: "From \"Task\"ative agents to Perceptive agents", date: "not displayed on the blog page as fetched (Part 1 of the Pedestal AI Knowledge Series, by Prem Ranga)", url: "https://www.pedestal.ai/engineering/from-task-ative-agents-to-perceptive-agents-2"}

  Supplementary non-blog pages read (labelled as such — product/announcement pages, not blog posts):
  - Agents product page: https://www.pedestal.ai/product/agents
  - Launch announcement (PR Newswire, 2026-11-17): https://www.prnewswire.com/news-releases/pedestal-ai-emerges-from-stealth-to-bring-ai-agents-into-real-world-supply-chain-and-logistics-operations-302941966.html

- **agent_workflows:**
  - Customer coordination (Agents product page): voice/SMS agent calls and texts every customer before delivery to confirm the window, collect access notes (e.g. gate codes), reschedule, and update the route plan / driver app — stated as 5,000+ calls a day at a Fortune 500 ecommerce company, 20%+ fewer missed deliveries.
  - Order processing (Agents product page): reads purchase orders from email, PDF and EDI, checks every line against price and stock, enters the order in the ERP, and routes anything unusual to a person. Document Intelligence variant (per third-party summaries of Pedestal's customer pages, not re-read in full here): ingests/validates thousands of documents a day against per-customer schemas and writes back to the ERP.
  - Labor optimization (Agents product page): compares tomorrow's workload with scheduled staff, recommends shift moves, gets the shift manager's approval in Slack, and writes the approved plan back to the WMS.
  - Predictive maintenance (Agents product page): watches sensor readings and maintenance records across a fleet, predicts failures, ranks risk, and escalates by severity — work order, Slack message to the terminal team, or a phone call to a ship's captain when cargo is at risk.
  - Operations analyst (Agents product page): always-on agent that watches the operation for defects, anomalies and issues, finds the cause, and flags it before it spreads.
  - Customs/shipping Q&A (Part 1, launch announcement): agents answer customers' customs and shipping questions grounded in specialists' knowledge (e.g. flagging Section 301 exposure, HTS misclassification risk, FDA holds on a shipment manifest).

- **stated_pain_points:**
  - Reliability — agents stall at 70–80% accuracy and nobody can tell on a given answer whether the system got it right; probabilistic models produce similar-looking but different answers ("From \"Task\"ative agents to Perceptive agents").
  - Accuracy — the last 15–25 accuracy points are tribal knowledge (exceptions, conventions, half-documented rules in senior employees' heads) that never made it into a training corpus or retrieval index ("From \"Task\"ative agents to Perceptive agents").
  - Latency / performance — stuffing knowledge into prompts swells them from 2K to 128K tokens; prefill latency grows quadratically; "Agents that answered in 3 seconds at 4K tokens take 18 seconds at 48K" ("From \"Task\"ative agents to Perceptive agents").
  - Cost — going from a 4K-token to a 32K-token prompt on the same question gives "4× the per-query dollar cost, 3× the latency, and … an accuracy drop of roughly 4 percentage points" ("From \"Task\"ative agents to Perceptive agents").
  - Cost / token efficiency in their own engineering — decomposing work into bounded-complexity tasks lets them "hand much of the implementation to cheaper models that also don't need as many tokens" ("Product Managing the System Around Your Agents").
  - Evals / "validate"ability — an agent can clear 85% accuracy on a test set and still not reach production because no one can defend an individual answer to a regulator, auditor or customer; pilots stall at the finish line for lack of an audit trail ("From \"Task\"ative agents to Perceptive agents").
  - Cache invalidation — provider prompt caching "has no notion of semantic invalidation: when a business rule changes, a cached prompt serves stale knowledge until explicitly flushed"; accuracy with knowledge stuffed in prompts with caching enabled "remains in the low 70s" ("The Value Framework in Perceptive agents").
  - Retrieval limits — RAG similarity is not semantic equivalence; RAG accuracy "plateaus in the low- to mid-70s" and cannot resolve ambiguous terms or execute deterministic computations ("The Value Framework in Perceptive agents").
  - Fine-tuning cadence — LoRA adapters cannot keep up: every business-rule change needs a new fine-tuning cycle, and adapted weights are not auditable ("The Value Framework in Perceptive agents").
  - Reliability / cost drift in production — between incidents and periodic reviews "a system can quietly become slower, more expensive, or less reliable without crossing a threshold"; a 200 ms latency increase may not trigger an alert yet still matter ("Beyond Alerts: Using AI to Continuously Improve Production Systems").
  - Integrations / messy data (launch announcement, not a blog post): supply-chain data is "fragmented and changes constantly, and operational logic sits in employees' heads" — agents must work on top of messy, disparate legacy ERP/TMS/WMS data.
  - Provider limits / rate limits: NOT stated in any post read. Any claim that Pedestal hits provider rate limits or needs request queueing is INFERRED from their stated scale (thousands of interactions/day), not their words.

- **infra_signals:**
  - Models/providers named in posts: Claude — the team leans on Claude to draft design documents/RFCs ("Product Managing the System Around Your Agents") and built a workflow using Claude Agent Skills ("Beyond Alerts"). Part 2 discusses OpenAI and Anthropic prompt caching and cites both providers' caching docs; no post names which frontier model(s) their production customer-facing agents run on.
  - Integrations/tooling named in posts: MCP integrations with GitHub, Sentry and internal product documentation; Linear for task tracking; pull-request checks ("Beyond Alerts", "Product Managing the System Around Your Agents").
  - Scale numbers stated: production agents "now participate in thousands of customer interactions every day" ("Beyond Alerts"); 5,000+ delivery-coordination calls a day and millions of customers reached a year (Agents product page, not a blog post).
  - Latency numbers stated: 3 s at 4K tokens vs 18 s at 48K tokens; accuracy peaks in an 8K–12K token "Goldilocks zone" and declines beyond ~16K ("From \"Task\"ative agents to Perceptive agents").
  - Reliability/eval practices stated: continuous (not incident- or calendar-driven) evaluation of production systems connecting telemetry + code + intent, with findings persisted across runs ("Beyond Alerts"); an execution/validation layer that runs generated code in a sandbox and "executes automated evaluations and returns traceable outputs" ("The Value Framework in Perceptive agents"); every engineering task carries exit criteria, code references and testing standards, with tests written alongside code ("Product Managing the System Around Your Agents").
  - Architecture stance stated: externalize knowledge into a versioned, auditable value framework / Context Layer; resolve business terms and execute deterministic computations outside the LLM, so the model gets a compact, signal-dense prompt (Parts 1 and 2).

- **hiring_signals:** None stated in the blog posts read — no roles, job openings or hiring skills are mentioned in any of the 4 posts. (Outside the blog: the launch announcement says the seed funding will be used to "expand Pedestal's product and engineering teams" and grow its go-to-market organization — an announcement statement, not a blog hiring signal.)

- **gateway_relevance:** Pedestal's own stated pains map most directly to the gateway's eval gate and cost telemetry: they name "validate"ability/audit trails and per-query cost (4× cost for worse answers at long context) as what blocks production, which is exactly what an eval gate plus per-client cost/latency telemetry measures. Their Part 2 critique of provider prompt caching — no semantic invalidation, stale rules served until flushed — is the gap an entity-guarded semantic cache is built to close, provided cached answers are partitioned and invalidated per order/shipment/customer entity rather than by prompt prefix alone. Queue+backpressure and provider fallback have no stated pain to attach to in their posts (INFERRED only, from their stated thousands-of-interactions-a-day scale), so they are the weakest part of the pitch to this company.


## Delta — 2026-12-13 (second research pass)

Everything below was read on pedestal.ai or the named third-party source on
2026-12-13. Items are NEW or CHANGED vs the 2026-12-09/10 profile above.

### Product surface expanded well beyond Agents
- Homepage redesigned: headline "AI for complex operations"; framing is now
  "Your Logistics Coworker" with three lines — Operational insights,
  **Predictions**, Agentic workflows. (pedestal.ai, read 2026-12-13)
- **NEW product: Predictions** — "Your AI data scientist"
  (pedestal.ai/product/predictions): builds predictive models from customer
  history, **backtests before saving** ("tests the model on months it never
  saw"), weekly **champion/challenger where "a person approves every
  change."** Page example (labelled on-page as sample data): ETA dates
  "1.3 days off on average, against 3.2 for your current rule."
- Agents page changed: adds "Build your own agent… from first idea to
  production in about a month"; systems list now also names Maintenance,
  Telematics, "Phone & text," "Slack & Teams"; footer: "Every agent runs on
  Knowledge, the Context Layer, with the same Intelligence behind it."
- **NEW integrations hub** (pedestal.ai/integrations) with per-warehouse
  pages. Databricks page read in full: governance via Unity Catalog;
  "Your VPC or on-prem — AWS, Azure, or GCP — Native to Snowflake,
  Databricks, SAP"; "Your data never leaves your environment"; "You leave,
  the code stays"; "GDPR compliant"; "SSO and role-based access."
  Snowflake and BigQuery pages exist with the same claims block
  (search-snippet level). Warehouse page: "Connects to Snowflake, Databricks,
  BigQuery, Fabric, and the operational systems around them — WMS, TMS, OMS,
  ERP." Homepage offers a live "Try it on Databricks" deployment.
- Third-party catalogue (agenccy.ai, compiled from Pedestal's own pages,
  Nov 2026 — not re-verified page-by-page): named products also include
  Intelligence (conversational analysis, recommendation cards in Slack/
  Teams), Knowledge (the Context Layer), Customer Portal (white-labelled
  answers/analytics for a customer's own customers), Document Intelligence
  (extraction/validation against "300+ or 400+ document formats").

### Customers are now named (profile previously had none)
- Homepage logo wall (read 2026-12-13): **Wayfair, US Farathane, Marcal,
  RESRG Automotive, Lakeside Book Company, Matson** — "Trusted by operations
  leaders in retail, manufacturing and transportation."
- **Maersk** customer story (pedestal.ai/customers/maersk): AI answers on
  customs data "built on the knowledge of its trade and compliance experts";
  expertise captured "in a governed knowledge layer, validated against
  Maersk's own data"; access being extended to selected customers. No hard
  metrics on the page.
- Homepage story cards: "A Fortune 500 retailer — 20% fewer missed
  deliveries"; "A paper goods manufacturer — 25+ critical insights a week,
  sent to the C-suite." TechCrunch (2026-11-17, read in full) identifies the
  20% deployment as "a major furniture company" whose system "would call
  customers 30 minutes before a delivery and collect any special
  instructions; if the call didn't go through, a text would be sent."
- New scale figure (warehouse page, snippet level): "20% missed-delivery
  reduction at 4M packages/month" (Retail & E-commerce).

### Pricing is now public (scoped go-live, not ongoing rates)
- Homepage (read 2026-12-13): "We get your logistics agents into production
  in 1 month" — 1. "1 hour — Pick your first use case"; 2. "1 week — Try a
  working prototype — No cost if it's a fit for both sides"; 3. "1 month —
  Go live in production — **$25K to $50K**." No per-seat/usage pricing on any
  page read; motion remains demo + scoping.

### Company facts enriched
- Full seed syndicate (TechCrunch 2026-11-17 + PR Newswire): led by Eclipse,
  with RRE, Converge VC, Timescale Ventures, VitalStage. CEO Raj Aggarwal
  confirmed; HQ Boston. No funding announcement after the 2026-11-17 seed
  as of 2026-12-13.
- Third-party only (beri.net, NOT verified on pedestal.ai): co-founders Raj
  Aggarwal (CEO, formerly GM of generative AI at AWS) and Henry Cipolla
  (CTO), previously Localytics and Demand Sage.
- "SOC 2 compliant" now stated on the homepage. Deployment emphasis:
  "Pedestal runs next to your data, in your cloud or on your data
  warehouse"; "Uses your access controls"; "Logs every action — Each step
  an agent takes is on record."
- TechCrunch (paraphrasing Aggarwal): deliveries are "particularly
  well-suited to training reinforcement learning systems… high volumes and
  easily measured outcomes."

### Blog
- 1 new post: "The Rubber Duck That Talks Back" — Jake Moses (no date
  shown; live on the site but not surfaced in the fetched /engineering
  index). Process post: voice dictation (Superwhisper/Wispr Flow), then
  "Claude takes the raw transcript" — the only model naming anywhere is
  internal tooling. Knowledge Series Part 3 still NOT published.

### Careers — still nothing verifiable
- No careers page or job listing reachable on pedestal.ai; no posting found
  on Greenhouse/Lever/Ashby. Third-party trackers conflict (Work Insiders
  lists 1 "Senior / Staff Software Engineer, AI" role while its own funding
  page says no public board; an H-1B aggregator lists a certified case for
  "Pedestal AI Inc.", Cambridge MA, "Software Development Engineer",
  $155,000/yr — aggregator data only). Caution: all "Senior AI/ML Engineer"
  results in search are Pedestal Health (a different company).
