"""Component 2: durable cache — entries survive restarts with guard,
TTL and invalidation semantics intact."""
import sys, time
sys.path.insert(0, "src")
from gateway.cache import SemanticCache
from gateway.embeddings import HashingEmbedder

P = "What is the status of order ORD-1001?"
R = "Order ORD-1001: In transit."

def _cache(path, **kw):
    return SemanticCache(HashingEmbedder(), store_path=str(path), **kw)

def test_entries_survive_restart(tmp_path):
    db = tmp_path / "cache.db"
    _cache(db).put(P, R, "mock-primary")
    restarted = _cache(db)
    hit = restarted.get(P)
    assert hit is not None and hit.response == R
    assert restarted.stats()["persistent"] is True

def test_guard_survives_restart(tmp_path):
    db = tmp_path / "cache.db"
    _cache(db).put(P, R, "mock-primary")
    restarted = _cache(db)
    # another entity's prompt must not be served the stored answer
    assert restarted.get("What is the status of order ORD-2002?") is None

def test_invalidation_survives_restart(tmp_path):
    db = tmp_path / "cache.db"
    c = _cache(db); c.put(P, R, "mock-primary")
    assert c.invalidate(entity_type="ORD") == 1
    assert _cache(db).get(P) is None

def test_ttl_still_applies_after_restart(tmp_path):
    db = tmp_path / "cache.db"
    _cache(db, ttl_s=0.05).put(P, R, "mock-primary")
    time.sleep(0.08)
    assert _cache(db, ttl_s=0.05).get(P) is None

def test_order_entry_never_persisted(tmp_path):
    db = tmp_path / "cache.db"
    c = _cache(db)
    c.put("Create order for 40 chairs to the Denver store", "Order created: ORD-1", "mock-primary")
    assert _cache(db).stats()["entries"] == 0

def test_load_respects_max_entries(tmp_path):
    db = tmp_path / "cache.db"
    c = _cache(db, max_entries=1000)
    for i in range(20):
        c.put(f"What is the status of order ORD-{5000 + i}?", f"Order ORD-{5000 + i}: In transit.", "mock-primary")
    restarted = _cache(db, max_entries=5)
    assert restarted.stats()["entries"] == 5
    # the survivors are the NEWEST entries
    assert restarted.get("What is the status of order ORD-5019?") is not None
    assert restarted.get("What is the status of order ORD-5000?") is None

def test_embedder_switch_drops_persisted_entries(tmp_path):
    """Stored vectors belong to the embedder that made them; a restart
    under a different embedder must drop them, never compare across
    vector spaces."""
    class OtherEmbedder:
        name = "other-384"
        def embed(self, text):
            v = [0.0] * 384; v[7] = 1.0; return v
    db = tmp_path / "cache.db"
    _cache(db).put(P, R, "mock-primary")
    restarted = SemanticCache(OtherEmbedder(), store_path=str(db))
    assert restarted.stats()["entries"] == 0
    assert restarted.stats()["invalidations"] == 1  # the drop is counted, not silent
    assert restarted.get(P) is None

def test_intent_scoped_invalidation(tmp_path):
    db = tmp_path / "cache.db"
    c = _cache(db)
    c.put(P, R, "mock-primary")
    c.put("When will order ORD-1001 arrive? What is the delivery ETA?",
          "Order ORD-1001: estimated delivery in 3 business days.", "mock-primary")
    assert c.invalidate(intent="eta") == 1
    restarted = _cache(db)
    assert restarted.get(P) is not None            # status entry survives
    assert restarted.stats()["entries"] == 1       # eta entry gone, durably
