import asyncio, sys
sys.path.insert(0, "src")
from gateway.main import ChatRequest, Gateway

def run(coro):
    return asyncio.run(coro)

def test_same_order_paraphrase_hits_cache():
    gw = Gateway()
    s1, b1, _ = run(gw.handle_chat(ChatRequest(prompt="What is the status of order ORD-1001?")))
    assert s1 == 200 and "ORD-1001" in b1["response"]
    s2, b2, _ = run(gw.handle_chat(ChatRequest(prompt="What is the status of order ORD-1001 please?")))
    assert s2 == 200 and b2["cache_hit"] is True and b2["response"] == b1["response"]

def test_different_order_never_hits_other_orders_answer():
    gw = Gateway()
    _, b1, _ = run(gw.handle_chat(ChatRequest(prompt="What is the status of order ORD-1001?")))
    s2, b2, _ = run(gw.handle_chat(ChatRequest(prompt="What is the status of order ORD-2002?")))
    assert s2 == 200 and b2["cache_hit"] is False
    assert "ORD-2002" in b2["response"] and b2["response"] != b1["response"]

def test_different_sku_never_hits():
    gw = Gateway()
    run(gw.handle_chat(ChatRequest(prompt="How many units of SKU-5001 are in stock?")))
    _, b2, _ = run(gw.handle_chat(ChatRequest(prompt="How many units of SKU-9002 are in stock?")))
    assert b2["cache_hit"] is False and "SKU-9002" in b2["response"]

def test_ops_answers_are_deterministic_per_entity():
    gw = Gateway()
    _, b1, _ = run(gw.handle_chat(ChatRequest(prompt="Track shipment SHP-7777, where is it?")))
    gw2 = Gateway()
    _, b2, _ = run(gw2.handle_chat(ChatRequest(prompt="Track shipment SHP-7777, where is it?")))
    assert b1["response"] == b2["response"]

def test_order_entry_creates_confirmation():
    gw = Gateway()
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt="Create order for 40 chairs to the Denver store")))
    assert s == 200 and "Order entry confirmed" in b["response"]

def test_cache_invalidation_by_entity_type_and_all():
    from gateway.cache import SemanticCache
    from gateway.embeddings import HashingEmbedder
    c = SemanticCache(HashingEmbedder())
    c.put("What is the status of order ORD-1001?", "shipped", "mock")
    c.put("Where is shipment SHP-3001?", "in transit", "mock")
    assert c.invalidate(entity_type="ORD") == 1
    assert c.get("Where is shipment SHP-3001?") is not None   # SHP partition untouched
    assert c.invalidate(entity_type="ORD") == 0               # already gone
    assert c.invalidate(all_entries=True) == 1
    assert c.stats()["invalidations"] == 2

def test_invalidate_endpoint():
    from fastapi.testclient import TestClient
    from gateway.main import create_app
    client = TestClient(create_app())
    client.post("/v1/chat", json={"prompt": "What is the status of order ORD-1001?", "client_id": "t"})
    r = client.post("/v1/cache/invalidate", json={"entity_type": "ORD", "reason": "context v3 published"})
    assert r.status_code == 200 and r.json()["invalidated"] == 1
