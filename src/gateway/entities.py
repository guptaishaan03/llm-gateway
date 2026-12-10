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

def entity_signature(text: str) -> tuple[str, ...]:
    """Sorted, normalised entity IDs mentioned in the text (may be empty)."""
    found = {f"{m.group(1).upper()}-{m.group(2)}" for m in _ENTITY.finditer(text)}
    return tuple(sorted(found))
