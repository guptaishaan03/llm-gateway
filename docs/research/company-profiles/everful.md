# Everful — Company Blog Profile

- **company:** Everful
- **what_they_build:** AI and data infrastructure for global commerce — a proprietary "world model" of supply and demand mapping what customers want, what factories can make, and how to move products between them. AI agents use it for sourcing and fulfillment for retailers and brands, and Everful handles fulfillment end to end (wholesale, dropshipping, and customization, all with low/no minimums).
- **funding_known:** not stated on blog
  - Note: funding is stated only in the company's Series A announcement on PR Newswire (labelled as an announcement below, not a blog post): $48.5 million Series A led by Vertex Ventures Southeast Asia & India and January Capital, with Square Peg and Lightspeed participating, announced 2026-11-19. No funding amount was found in the blog posts read.
- **blog_url:** https://www.everfulwholesale.com/blog/page/2/?adgroupid=52632243170931&adid=52632243171131&campaignid=52608606642931
  - This is "The Everful Edit — An insider's read on wholesale" on everfulwholesale.com. It is a real blog, but it is a retailer-education / buying-guide blog for boutiques and small retailers, not an engineering or product blog. No engineering blog, product changelog, or AI/agent technical posts were found in search (2026-12-09). The AI/world-model claims come only from the Series A announcement and product pages, labelled as such below.

## posts_read

- {title: "Wholesale suppliers with no minimum order: how to find one without getting burned", date: "2026-06-04 (published; updated 2026-09-17)", url: "https://www.everfulwholesale.com/blog/wholesale-suppliers-no-minimum-order/"}
- {title: "Lunar New Year 2027 factory closures: How factory-direct buyers should plan", date: "2026-11-30", url: "https://www.everfulwholesale.com/blog/lunar-new-year-2027-factory-closures/"}
- {title: "Wholesale payment terms explained: Pay-per-order, net terms and paying as you sell", date: "2026-12-07", url: "https://www.everfulwholesale.com/blog/wholesale-payment-terms-explained/"}
- {title: "[ANNOUNCEMENT, not blog] Everful Raises $48.5 Million Series A to Build the AI Infrastructure Layer for Global Commerce", date: "2026-11-19", url: "https://www.prnewswire.com/news-releases/everful-raises-48-5-million-series-a-to-build-the-ai-infrastructure-layer-for-global-commerce-302945927.html"}
- {title: "[PRODUCT PAGE, not blog] Wholesale Boutique Suppliers with No Minimums | Everful", date: "not dated on page", url: "https://www.everfulwholesale.com/boutique-wholesale-sourcing"}

Total actually read in full: 3 blog posts + 1 announcement + 1 product page = 5 pages.

## agent_workflows

From the Series A announcement (the only source that describes the agents; the blog does not describe agent internals):

- Identify trending products for retailers/brands.
- Find and vet new factories; continuously score every factory using quality data from Everful's own inspections.
- Manage all communications throughout each order.
- Support buying modes: wholesale, dropshipping, and customization / private label, all with low minimums.
- Handle fulfillment end to end, from order through delivery.
- Feedback loop: every order, inspection, and delivery feeds the world model, so the system is claimed to get smarter with each transaction.

From the blog / product pages (human-facing ops workflows, not stated to be agent-run):

- Supplier vetting via a 5-question checklist: sourcing origin, who inspects, reachable support, start-small, what happens if it arrives wrong — "Wholesale suppliers with no minimum order: how to find one without getting burned".
- In-house hand-inspection of every order before it ships; factories vetted and rated before reaching the catalogue — product page and same blog post above.
- Order planning around factory closures: order cutoffs, buffer time (add 2–3 weeks late Jan–mid-Mar), weekly order-status checks, smaller split orders — "Lunar New Year 2027 factory closures: How factory-direct buyers should plan".
- Payment-timing workflow for retailers: pay-per-order vs. net terms vs. pay-as-it-sells (dropshipping), split across reorders / new-product tests / seasonal stock — "Wholesale payment terms explained: Pay-per-order, net terms and paying as you sell".

## stated_pain_points

Each item is a pain Everful itself names, with the source post. No engineering pains (LLM cost, latency, provider limits, evals) are named in any post read — see the INFERRED note at the end.

- Manual, fragmented sourcing work: "much of the work still runs by hand. Most retailers and brands buy through layers of middlemen and endless email threads" — "[ANNOUNCEMENT] Everful Raises $48.5 Million Series A to Build the AI Infrastructure Layer for Global Commerce"
- Scattered, multilingual information no human team can track: "The information needed to do better is scattered across thousands of sources in multiple languages, and no human team can keep up." — "[ANNOUNCEMENT] Everful Raises $48.5 Million Series A to Build the AI Infrastructure Layer for Global Commerce"
- High minimum orders hurting margins and leaving out-of-trend stock: "high minimum orders that eat into margins and leave them holding out-of-trend stock" — "[ANNOUNCEMENT] Everful Raises $48.5 Million Series A to Build the AI Infrastructure Layer for Global Commerce"
- Small retailers cannot find trusted suppliers: "Small retailers struggle to find suppliers, and struggle even more to find ones they can trust" (Vertex investor quote in the announcement) — "[ANNOUNCEMENT] Everful Raises $48.5 Million Series A to Build the AI Infrastructure Layer for Global Commerce"
- Supplier risk distinct from inventory risk — wrong items, inconsistent quality, unreachable support, no inspection step: "A low minimum reduces inventory risk. It does nothing about supplier risk" — "Wholesale suppliers with no minimum order: how to find one without getting burned"
- Factory-closure disruption: official 9-day holiday but 6–8 week slowdown, order cutoffs weeks early, factories reopening at ~35% workforce, up to 25% of workers not returning, quality slipping on first post-restart batches, port congestion / cancelled sailings — "Lunar New Year 2027 factory closures: How factory-direct buyers should plan"
- Retailer cash-flow squeeze from payment timing and inventory costs: 99% of retail employer firms reported a financial challenge and 45% of small businesses reported cash-flow problems (surveys cited in the post); credit limits running out in peak season; late-payment fees / paused accounts — "Wholesale payment terms explained: Pay-per-order, net terms and paying as you sell"
- INFERRED (not stated by Everful): LLM cost, latency, provider rate limits, reliability of model calls, and eval/testing of agents are never mentioned in the blog, announcement, or product page read. Any gateway cost/latency/reliability pain for Everful is inference from its stated scale and multilingual, multi-order agent workload, not their words.

## infra_signals

- Models/providers: No model or provider names stated anywhere read. Announcement only says, generically, that "large language models and computer vision can read, reason over and act on messy, multilingual supply data at a scale that wasn't possible even two years ago," and that factories have digitized (ready stock, small batches) so agents can "find and coordinate them in real time."
- Scale numbers (all company-stated in the announcement, not independently verified in the posts): ships more than 5 million pieces a month; retailers/brands in over 60 countries; more than 30,000 vetted factory partners; catalog of more than 20 million items; on track to reach $100 million in annualized revenue by year-end (2026). Product page adds: adds 10K+ products a day; 24/7 concierge support.
- Reliability / quality signals (operational, not software): every order hand-inspected in-house before shipping; every factory continuously scored on Everful's own inspection data; delivery estimate shown before ordering, with $10 back automatically if a delivery runs past its estimated date (Everful Guarantee, product page); order tracking showing status of each item/parcel in one view (Lunar New Year post).
- Latency: No latency numbers stated. Only qualitative claims: operate "at a speed and scale that traditional sourcing can't match" (announcement).
- Eval/testing practices: None stated for AI/agents. No benchmarks, eval harness, or model testing described. The closest analogue is factory quality scoring from inspection data — a business process, not an LLM eval practice.
- Missing: no engineering blog, no architecture posts, no API/docs for external developers found, no mention of caching, queues, fallback, or per-client cost tracking.

## hiring_signals

- None in the posts read. No roles, skills, or hiring mentions appear in the 3 blog posts, the Series A announcement, or the product page read.
- The announcement only states use of proceeds: deepen U.S. presence (largest market), expand in Europe, and expand its world model, AI agents, and fulfillment infrastructure. No specific roles named.

## gateway_relevance

Entity guard + eval gate map most directly: Everful's agents manage communications and scoring across 30,000+ factories and 20M+ items, where a cached answer for one order/factory must never leak to another — exactly the llm-gateway entity-guarded semantic cache partition (ORD/SHP/PO/SKU/INV/TRK signature). Its continuous factory scoring from inspection data is an eval-like quality loop the gateway's eval gate pattern parallels for agent outputs. Semantic cache and cost telemetry are INFERRED relevance only — repeated trending-product / supplier lookups across retailers look cacheable and 5M pieces/month implies large agent-call volume, but Everful states no LLM cost, latency, provider-limit, or reliability pain in any post read, so queue+backpressure and provider fallback have no stated-pain anchor here.
