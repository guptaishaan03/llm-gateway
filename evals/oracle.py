"""Independent oracle for ops answers (SPEC_V3 §4, D-V3-3).

The oracle recomputes the correct answer for an ops prompt FROM THE
SPEC of the ops world — deterministic per-entity values derived from
the entity ID hash — without calling the provider. It shares no code
with providers.ops_response: the status list, hash rule, ETA/stock/PO
formulas and knowledge texts are restated here from the documented
behaviour, so a bug in the provider (or in this oracle) shows up as an
ORACLE_MISMATCH instead of passing silently.
"""
from __future__ import annotations
import hashlib, re, sys
sys.path.insert(0, "src")
from gateway.entities import entity_signature
from gateway.intents import intent_of

_STATUSES = ["Processing at origin warehouse", "In transit",
             "Out for delivery", "Delayed at regional hub", "Delivered"]

_KNOWLEDGE = [
    (("tms", "stand"), "TMS stands for Transportation Management System."),
    (("wms", "stand"), "WMS stands for Warehouse Management System."),
    (("bill of lading",), "A bill of lading is the carrier contract and receipt for a shipment, listing goods, origin, and destination."),
    (("cross-dock",), "Cross-docking moves goods directly from inbound to outbound transport with minimal warehouse storage time."),
    (("3pl",), "A 3PL is a third-party logistics provider that handles warehousing, fulfilment, or transport for a shipper."),
    (("lead time",), "Lead time is the elapsed time between placing an order and receiving it."),
    (("capital", "france"), "Paris is the capital of France."),
    (("capital", "japan"), "Tokyo is the capital of Japan."),
]

def _h(text: str) -> int:
    return int(hashlib.md5(text.encode()).hexdigest()[:6], 16)

def oracle_answer(prompt: str) -> str | None:
    """The one correct response for this prompt, or None if the prompt
    is outside the ops world's spec (generic fallback territory)."""
    low = prompt.lower()
    for keys, answer in _KNOWLEDGE:
        if all(k in low for k in keys):
            return answer
    sig = entity_signature(prompt)
    entity = sig[0] if sig else None
    intent = intent_of(prompt)
    if intent == "order_entry":
        oid = f"ORD-{1000 + _h(low) % 9000}"
        return f"Order entry confirmed: created order {oid} and sent it to the warehouse queue."
    if entity is None:
        return None
    if intent == "status":
        status = _STATUSES[_h(entity) % len(_STATUSES)]
        noun = "Order" if entity.startswith("ORD") else "Shipment"
        return f"{noun} {entity}: status is {status}."
    if intent == "eta":
        days = 1 + _h(entity + "eta") % 6
        return f"{entity}: estimated delivery in {days} business days."
    if intent == "inventory":
        qty = _h(entity) % 500
        return f"SKU {entity}: {qty} units available in warehouse stock."
    if intent == "po_status":
        state = "approved" if _h(entity) % 2 == 0 else "pending approval"
        return f"Purchase order {entity}: {state}."
    return None

def grade(prompt: str, response: str) -> tuple[bool, str]:
    """End-state grade: does the response carry the oracle's value for
    the asked entity and intent? Returns (ok, detail)."""
    expected = oracle_answer(prompt)
    if expected is None:
        return False, "no oracle answer for prompt"
    intent = intent_of(prompt)
    if intent == "status":
        m = re.search(r"status is (.+)\.", response)
        want = re.search(r"status is (.+)\.", expected)
        ok = bool(m and want and m.group(1) == want.group(1))
        return ok, f"status value {'matches' if ok else 'differs'}"
    if intent == "eta":
        m = re.search(r"in (\d+) business days", response)
        want = re.search(r"in (\d+) business days", expected)
        ok = bool(m and want and m.group(1) == want.group(1))
        return ok, f"eta days {'match' if ok else 'differ'}"
    if intent == "inventory":
        m = re.search(r"(\d+) units available", response)
        want = re.search(r"(\d+) units available", expected)
        ok = bool(m and want and m.group(1) == want.group(1))
        return ok, f"stock qty {'matches' if ok else 'differs'}"
    if intent == "po_status":
        want_state = "pending approval" if "pending approval" in expected else "approved"
        ok = want_state in response
        return ok, f"po state {'matches' if ok else 'differs'}"
    # knowledge and order_entry are exact-text worlds
    return response == expected, "exact text match" if response == expected else "text differs from oracle"
