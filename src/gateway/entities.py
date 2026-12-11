"""Entity extraction for cache safety.

The central correctness problem of semantic caching in ops traffic:
"What is the status of order ORD-1001?" and "...ORD-2002?" are
semantically near-identical prompts with *different correct answers*.
A pure similarity cache will happily serve order 1001's status for
order 2002. The fix (Huyen, Designing ML Systems ch.6 — cache keys must
capture everything the answer depends on): partition the cache by an
entity signature. A cached entry is only eligible for prompts whose
entity signature matches exactly; similarity is compared *within* a
partition, never across one.
"""
from __future__ import annotations
import re

_ENTITY = re.compile(r"\b(ORD|SHP|PO|SKU|INV|TRK)[-\s]?(\d{3,})\b", re.IGNORECASE)

# Knowledge topics whose answers are as entity-specific as any order ID:
# "What does TMS stand for?" and "What does WMS stand for?" differ by one
# letter and have different correct answers, so the topic belongs in the
# signature exactly like an entity ID (found by the v3 pass^k gate).
_TOPICS = ("TMS", "WMS", "3PL")

def entity_signature(text: str) -> tuple[str, ...]:
    """Sorted, normalised entity IDs mentioned in the text (may be empty)."""
    found = {f"{m.group(1).upper()}-{m.group(2)}" for m in _ENTITY.finditer(text)}
    low = text.upper()
    for t in _TOPICS:
        if re.search(rf"\b{t}\b", low):
            found.add(f"KB-{t}")
    return tuple(sorted(found))
