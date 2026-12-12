"""SPEC_V4 tests: cascade routing, high-stakes cache verification,
CoDel-style delay shedding."""
import asyncio, sys
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.config import Settings
from gateway.main import ChatRequest, Gateway
from gateway.providers import cheap_confidence
from oracle import oracle_answer

BIG = dict(rate_capacity=100000, rate_refill_per_s=100000.0)

def _run(gw, prompts):
    async def go():
        out = []
        for p in prompts:
            _, body, _ = await gw.handle_chat(ChatRequest(prompt=p))
            out.append(body)
        return out
    return asyncio.run(go())

def test_confidence_separates_easy_from_hard():
    assert cheap_confidence("What is the status of order ORD-1001?") >= 0.9
    assert cheap_confidence("Compare the status of order ORD-1001 and shipment SHP-2002 for the call") < 0.5
    assert cheap_confidence("Create order for 40 chairs to the Denver store") < 0.5
    assert cheap_confidence("hello there, how are you today?") < 0.5

def test_cascade_escalates_hard_prompts_only():
    gw = Gateway(Settings(cascade_tau=0.45, cache_threshold=2.0, **BIG))
    bodies = _run(gw, ["What is the status of order ORD-1001?",
                       "Compare the status of order ORD-1001 and shipment SHP-2002 for the call"])
    assert bodies[0]["provider"] == "mock-cheap"
    assert bodies[0]["response"] == oracle_answer("What is the status of order ORD-1001?")
    assert bodies[1]["provider"] != "mock-cheap" and gw.escalations == 1
    assert bodies[1]["response"] == oracle_answer(
        "Compare the status of order ORD-1001 and shipment SHP-2002 for the call")

def test_verification_catches_stale_po_entry():
    gw = Gateway(Settings(**BIG))
    p = "What is the status of purchase order PO-4400?"
    gw.cache.put(p, "PO-4400: STALE wrong state.", "mock-primary")
    body = _run(gw, [p])[0]
    assert body.get("verification_catch") is True
    assert body["response"] == oracle_answer(p)
    assert gw.verification_catches == 1

def test_verification_serves_agreeing_entry():
    gw = Gateway(Settings(**BIG))
    p = "What is the status of purchase order PO-4400?"
    gw.cache.put(p, oracle_answer(p), "mock-primary")
    body = _run(gw, [p])[0]
    assert body.get("cache_verified") is True and body.get("cache_hit") is True
    assert gw.verifications == 1 and gw.verification_catches == 0

def test_low_stakes_hit_is_not_verified():
    gw = Gateway(Settings(**BIG))
    p = "What is the status of order ORD-1001?"
    gw.cache.put(p, oracle_answer(p), "mock-primary")
    body = _run(gw, [p])[0]
    assert body.get("cache_hit") is True and gw.verifications == 0

def test_codel_sheds_stale_waiters_under_overload():
    gw = Gateway(Settings(shed_policy="delay", shed_target_ms=50,
                          shed_interval_ms=10, queue_max_waiting=1000,
                          cache_threshold=2.0, **BIG))
    async def burst():
        return await asyncio.gather(*(
            gw.handle_chat(ChatRequest(prompt=f"What is the status of order ORD-{30000 + i}?"))
            for i in range(120)))
    results = asyncio.run(burst())
    statuses = [s for s, _, _ in results]
    assert gw.shed_delay_count > 0
    assert 503 in statuses and 200 in statuses

def test_transformer_embedder_when_available():
    """D3 component: real embeddings behind the same interface. Skipped
    (not failed) where the model is not installed/cached — CI runs the
    deterministic hashing embedder by default."""
    import pytest
    try:
        from gateway.embeddings import TransformerEmbedder, cosine
    except Exception:
        pytest.skip("fastembed not installed")
    try:
        e = TransformerEmbedder()
    except Exception:
        pytest.skip("transformer model not available")
    a = e.embed("What is the status of order ORD-1001?")
    b = e.embed("Please tell me the current status of ORD-1001")
    c = e.embed("How many units of SKU-5001 are available in inventory?")
    assert len(a) == 384
    assert cosine(a, b) > cosine(a, c)
