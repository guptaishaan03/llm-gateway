# Company Blog Profile: Modern Industrials

- **company:** Modern Industrials (New York, founded 2025; co-founders Austin Mao, CEO; Ankit Bhargava, CTO; Vatsal Bhargava, CPO)

- **what_they_build:** Custom AI agents for industrial and building-materials manufacturers and distributors, built around how each customer already operates rather than as a rip-and-replace system. The agents plug into the customer's existing ERP and business systems and automate back-office and commercial workflows across sales, procurement, inventory management, operations, and customer engagement.

- **funding_known:** $6 million seed, announced November 19, 2026, led by Glasswing Ventures, co-led by TMV, joined by a16z speedrun and others — stated in the company's own blog announcement post (see posts_read).

## Blog status — read this first

**Modern Industrials has no real blog.** Its blog index page (https://www.modernindustrials.com/blog, read 2026-12-09) contains exactly **one** original company post — the November 19, 2026 seed-funding announcement, which is a reposted GlobeNewswire press release. Everything else on the blog page is a list of links out to third-party press coverage of that same announcement (Industrial Supply Magazine, Distribution Strategy Group, Markets Insider, Yahoo Finance, Pulse 2.0, The SaaS News, etc.). There are **no** engineering posts, product deep-dives, or technical posts of any kind.

Because no 3 substantive blog posts exist, this profile is built from the one announcement post plus the company's product/homepage and team pages, labelled as such below. Material is thin and entirely announcement/marketing-grade; there is no public technical writing to mine.

- **blog_url:** https://www.modernindustrials.com/blog

- **posts_read:**
  - {title: "Modern Industrials Raises $6M to Deploy Custom AI Solutions to Manufacturers and Distributors", date: "November 19, 2026", url: "https://www.modernindustrials.com/blog/modern-industrials-raises-6m", type: "blog post — the blog's only original post; a GlobeNewswire funding announcement"}
  - {title: "Modern Industrials - The AI Agent Platform for Manufacturers and Distributors (homepage / product page, incl. FAQ)", date: "undated (read 2026-12-09)", url: "https://www.modernindustrials.com/", type: "product page — NOT a blog post, used because the blog has no further posts"}
  - {title: "Team | Modern Industrials (about page)", date: "undated (read 2026-12-09)", url: "https://www.modernindustrials.com/about", type: "company page — NOT a blog post, used for team/hiring context only"}

## agent_workflows

Concrete ops workflows their agents run, as stated on the announcement post and homepage:

- **Quoting** — generating quotes for customers (announcement post; homepage FAQ places this under sales).
- **Order entry** — taking orders into the customer's systems (announcement post).
- **Demand planning** (announcement post).
- **Vendor management** (announcement post).
- **Customer support / customer engagement** (announcement post).
- **Procurement** workflows (announcement post; homepage FAQ).
- **Inventory management** (announcement post).
- **Sales execution / sales analytics** — homepage FAQ: solutions "span across sales, procurement, finance, and operations functions. Our AI agents work across your systems and data to answer questions, generate insights, make decisions, and execute work."
- **Finance** function workflows (homepage FAQ only).

ERP / system integrations named on the homepage: SAP, Oracle NetSuite, JD Edwards EnterpriseOne, DMSi Agility, Epicor Eclipse, Epicor Prophet 21, Epicor BisTrack, Acumatica, Infor CloudSuite Distribution, ECI Spruce, Microsoft Dynamics 365, Ramco.

Deployment pattern stated in the homepage FAQ: systems are **read-only until the customer grants write access**, write access is scoped to specific approved actions, most customers start with humans reviewing everything, and automation is expanded only once the system "proves accurate on their real order flow."

## stated_pain_points

Pains the company itself names. All are customer/business pains; **none of the posts name LLM cost, LLM latency, provider rate limits, or eval infrastructure as pains** — those categories are simply absent from their public writing.

- Fragmented workflows and legacy software in a "$9T+ industry"; core infrastructure "built decades ago," creating "messy processes and siloed data" — "Modern Industrials Raises $6M…" (announcement post)
- Manual work bridging the gaps: operations rely on "endless manual work to bridge the gap between emails, spreadsheets, and business systems," resulting in "inefficient operations, inconsistent execution, and billions in lost revenue, margin, and productivity" — "Modern Industrials Raises $6M…" (announcement post)
- Workflows are hard to automate because of "the complexity, nuance, and variability inherent in the industry" (Glasswing's Rudina Seseri, quoted in the post) — "Modern Industrials Raises $6M…" (announcement post)
- Rigid traditional software: "Traditional software has forced businesses to conform to rigid systems" (CEO Austin Mao, quoted in the post) — "Modern Industrials Raises $6M…" (announcement post)
- "Antiquated Processes: Manual workflows across systems; Slow and unreliable response times; Inconsistent and error-prone outputs; Limited visibility into the business" — homepage (product page, not a blog post)
- Cost / speed / accuracy framed as before-state pains on the homepage: "From expensive to efficient" (cost), "From hours to minutes" (speed), "From error-prone to reliable… Eliminate guesswork and fat-fingers" (accuracy) — homepage (product page, not a blog post)
- INFERRED (not their words): a custom-agents-per-customer model implies per-customer integration and maintenance burden, and order-entry/quoting errors carry direct revenue/margin cost — but Modern Industrials does not state either point in these pages.

## infra_signals

Very thin — no technical infrastructure is disclosed anywhere in the material read:

- **Models / providers:** None named. No LLM provider, model name, or model version appears in the announcement post, homepage, or team page. The only model-adjacent language is investor Rudina Seseri's quote citing "advances in reasoning and agentic AI" — "Modern Industrials Raises $6M…" (announcement post).
- **Latency / speed:** Only marketing-level: homepage promises outputs go "from hours to minutes" and scale "from 9 to 5 to 24/7." No latency numbers, throughput, or scale figures of any kind.
- **Reliability:** Homepage promises "fast, reliable, and accurate outputs" and "intelligent orchestration across the business"; the announcement's stated deployment goal is "faster execution, greater reliability, lower costs." No SLOs, error rates, or uptime figures.
- **Eval / testing practices:** No evals, benchmarks, or testing methodology are described. The closest signal is the homepage FAQ's rollout practice: humans review everything at first, write access is granted per approved action, and autonomy expands once the system "proves accurate on their real order flow" — an accuracy-gated rollout, but no eval harness is mentioned.
- **Team background (not infra, but capability signal):** CTO Ankit Bhargava formerly xAI and Uber; CPO Vatsal Bhargava formerly a machine learning engineer at Google; founding engineers from Palantir and Meta; CEO from McKinsey (announcement post and team page).

## hiring_signals

- In the announcement post: the funding "will help us accelerate development, expand our team" (CEO quote) — no specific roles or skills named in any post.
- No roles, skills, or job descriptions are mentioned anywhere in the blog post, homepage, or team page read. (Third-party job-board listings exist but are outside the blog/posts scope of this profile and are not used.)

## gateway_relevance

Their stated pains are accuracy and reliability on order-flow work (error-prone outputs, inconsistent execution, proving accuracy on real orders before autonomy expands), which maps most directly to the gateway's **entity guard** (a quote or order-entry answer for one order/customer can never be served from another's cached context) and **eval gate** (accuracy proven per workflow before rollout). Their quoting/order-entry volume is repetitive, catalog- and pricing-driven work, so **semantic cache** plus **per-client cost telemetry** maps to their "expensive to efficient / lower costs" promise — though note they never publicly name LLM cost, latency, or provider limits as pains, so this relevance is inferred from their workflow shape, not from their stated infra needs.
