"""SPEC_V3 acceptance tests (A1): the unguarded arm must reproduce
cross-entity negative hits on adversarial traffic, the guarded arm must
show zero, the intent classifier must cover all 7 intents, and the
oracle must agree with the provider on fresh answers."""
import asyncio, sys
sys.path.insert(0, "src")
sys.path.insert(0, "evals")
from gateway.cache import SemanticCache
from gateway.config import Settings
from gateway.embeddings import HashingEmbedder
from gateway.intents import intent_of
from gateway.main import ChatRequest, Gateway
from oracle import grade, oracle_answer

ADVERSARIAL = [
    "What is the status of order ORD-1001?",
    "What is the status of order ORD-2002?",
    "What is the status of order ORD-3456?",
]

def _run(gw, prompts):
    async def go():
        out = []
        for p in prompts:
            _, body, _ = await gw.handle_chat(ChatRequest(prompt=p, client_id="adv"))
            out.append(body)
        return out
    return asyncio.run(go())

def _negative_hits(bodies, prompts):
    nh_entity = nh_intent = 0
    for p, b in zip(prompts, bodies):
        if b.get("cache_hit") and b.get("response") != oracle_answer(p):
            from gateway.entities import entity_signature
            if entity_signature(b["response"]) != entity_signature(p):
                nh_entity += 1
            else:
                nh_intent += 1
    return nh_entity, nh_intent

def test_adversarial_unguarded_reproduces_nh_entity():
    gw = Gateway(Settings(entity_guard=False, rate_capacity=100000, rate_refill_per_s=100000.0))
    bodies = _run(gw, ADVERSARIAL)
    nh_e, _ = _negative_hits(bodies, ADVERSARIAL)
    assert nh_e > 0, "unguarded cache must serve at least one wrong-entity answer on adversarial traffic"

def test_adversarial_guarded_has_zero_nh_entity():
    gw = Gateway(Settings(entity_guard=True, rate_capacity=100000, rate_refill_per_s=100000.0))
    bodies = _run(gw, ADVERSARIAL)
    nh_e, nh_i = _negative_hits(bodies, ADVERSARIAL)
    assert nh_e == 0 and nh_i == 0
    # and every answer names its own entity
    for p, b in zip(ADVERSARIAL, bodies):
        from gateway.entities import entity_signature
        assert entity_signature(b["response"]) == entity_signature(p)

def test_intent_classifier_covers_all_seven():
    cases = {
        "What is the status of order ORD-1001?": "status",
        "When will order ORD-1001 arrive? What is the delivery ETA?": "eta",
        "How many units of SKU-5001 are in stock?": "inventory",
        "Is purchase order PO-4400 approved? What is its status?": "po_status",
        "Create order for 40 chairs to the Denver store": "order_entry",
        "What does TMS stand for?": "knowledge",
        "Hello, how are you today?": "generic",
    }
    for prompt, want in cases.items():
        assert intent_of(prompt) == want, (prompt, intent_of(prompt))

def test_oracle_agrees_with_provider_on_fresh_answers():
    gw = Gateway(Settings(cache_threshold=2.0, rate_capacity=100000, rate_refill_per_s=100000.0))
    prompts = [
        "What is the status of order ORD-1001?",
        "When will shipment SHP-7777 arrive? What is the delivery ETA?",
        "How many units of SKU-5001 are in stock?",
        "Is purchase order PO-4400 approved? What is its status?",
        "What does WMS stand for?",
        "Create order for 40 chairs to the Denver store",
        "Track TRK-31415, where is it?",
    ]
    bodies = _run(gw, prompts)
    for p, b in zip(prompts, bodies):
        assert b["response"] == oracle_answer(p), p
        ok, _ = grade(p, b["response"])
        assert ok, p

def test_cache_entry_records_intent():
    c = SemanticCache(HashingEmbedder())
    c.put("When will order ORD-1001 arrive?", "x", "mock")
    entry = c.get("When will order ORD-1001 arrive?")
    assert entry is not None and entry.intent == "eta"

def test_golden_variants_keep_their_intent():
    """SPEC_V3 §10 mitigation: a paraphrase that changes intent would
    corrupt pass^k, so every variant's classifier label is asserted."""
    import json as _json
    for line in open("evals/ops_golden.jsonl"):
        row = _json.loads(line)
        assert intent_of(row["prompt"]) == row["grade"]["intent"], row["prompt"]
        for v in row["variants"]:
            assert intent_of(v) == row["grade"]["intent"], v

def test_knowledge_topic_twins_get_their_own_answers():
    """TMS/WMS differ by one letter; the guarded cache must not serve
    one topic's answer for the other (pass^k gate finding, v3)."""
    gw = Gateway(Settings(rate_capacity=100000, rate_refill_per_s=100000.0))
    bodies = _run(gw, ["What does TMS stand for?", "WMS — what does it stand for?",
                       "What does WMS stand for?", "TMS — what does it stand for?"])
    assert "Warehouse Management System" in bodies[1]["response"]
    assert "Transportation Management System" in bodies[3]["response"]

def test_order_entry_is_never_cached():
    """Two different order prompts must create two different orders;
    a cached confirmation would repeat the first order's ID."""
    gw = Gateway(Settings(rate_capacity=100000, rate_refill_per_s=100000.0))
    bodies = _run(gw, ["Create order for 40 chairs to the Denver store",
                       "Place order for 40 chairs to the Denver store"])
    assert bodies[0]["response"] != bodies[1]["response"]
    assert not bodies[1].get("cache_hit")
