# DRAFT — NOT SENT (show-before-send rule: Ishaan reviews and sends himself)

## LinkedIn connection note (under 200 characters)
I am an AI engineer building applications and automation in marketing. I built an ops agent system from Pedestal's blog and measured the cache failure it describes. I would love to learn more.

(192 characters, verified — adjust the name/context per person.)

## Email / longer message version
Subject: Built a small system to test your caching argument — measured it

Hi [Name],

I am an AI engineer building applications and automation in marketing.
Your team's writing on why provider prompt caching fails in
production — no semantic invalidation, no way to validate answers, no
cost visibility until the invoice — became the spec for a project I
built to learn from it:

- an LLM gateway whose semantic cache is partitioned by entity ID,
  invalidated by a versioned context layer when business rules change;
- an agent system (OpsGraph) covering the ops workflows your product
  describes, calling the gateway for every model request;
- an eval gate graded by an independent oracle, with paraphrase
  consistency (pass^k) and production-weighted confidence intervals.

The measurement that convinced me your critique is right: on 600 ops
requests, an unguarded similarity cache hit 98.5% of the time — and
83% of those hits were another entity's answer served as fact. The
entity-guarded version kept a 90.3% hit rate with zero wrong answers.

Everything is public, with the failures and limits written down next
to the numbers:
https://github.com/guptaishaan03/llm-gateway/blob/main/docs/SHOWCASE.md

I would genuinely value a practitioner's read on where the design is
naive — especially the verification policy for high-stakes cache hits,
which I priced but am not sure I scoped right. Fifteen minutes, or a
reply here, either means a lot.

Thank you for writing the kind of blog engineers can build against.

Ishaan Gupta
