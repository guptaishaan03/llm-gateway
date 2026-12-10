# Context — read before changing this repo
- Two-book rule: consult Kleppmann (DDIA) for data/systems decisions and
  Huyen (Designing ML Systems) for system-around-the-model decisions, and
  log chapter/concept in ARCHITECTURE.md's decision log.
- Innovation rule: for any new subsystem, list alternatives first and let a
  bench decide; prefer contextual/NLP methods over regex/word-matching.
- Honesty rule: published numbers must come from a run in results/ or
  BENCH.md with its command; mock-provider limits are stated, never hidden.
- Data-quality rule: expect duplicate/conflicting/missing inputs; validate
  at the API boundary (pydantic) and in evals.
