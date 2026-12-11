"""Intent classification for ops prompts (SPEC_V3 §4).

Intent is the second axis a cached answer depends on: the same entity
asked about with a different intent ("status of ORD-1001" vs "ETA of
ORD-1001") has a different correct answer. This classifier is written
independently of the provider's responder logic (same keyword families,
separate implementation — SPEC_V3 §6, oracle independence), so it can be
used to grade the provider and the cache without sharing their bugs.

Intents: status, eta, inventory, po_status, order_entry, knowledge,
generic.
"""
from __future__ import annotations
from .entities import entity_signature

_KNOWLEDGE_MARKERS = (
    "stand for", "bill of lading", "cross-dock", "cross docking", "3pl",
    "lead time", "capital of", "photosynthesis", "boil",
)

def intent_of(prompt: str) -> str:
    low = prompt.lower()
    sig = entity_signature(prompt)
    entity = sig[0] if sig else None
    if any(k in low for k in _KNOWLEDGE_MARKERS):
        return "knowledge"
    if any(k in low for k in ("create order", "place order", "place a new order", "new order")):
        return "order_entry"
    if entity and entity.startswith("PO"):
        return "po_status"
    if entity and entity.startswith("SKU"):
        return "inventory"
    if "eta" in low or "arrive" in low or "when will" in low or "delivery" in low:
        return "eta"
    if entity:
        return "status"
    return "generic"
