"""Component 5: auth + tenant quotas + RBAC.

Auth is opt-in (GW_AUTH_ENABLED), exactly like GW_EMBEDDER/GW_PROVIDER:
with it off, nothing in this file's machinery engages and the gateway
behaves as it did before (covered by the last test + the whole
pre-existing suite passing unchanged).

Keys used here:
  reader key   rk-reader  tenant acme    role reader
  operator key ok-ops     tenant acme    role operator
  admin key    ak-admin   tenant acme    role admin
  other-tenant bk-beta    tenant beta    role operator
"""
import asyncio
import sys

sys.path.insert(0, "src")
from fastapi.testclient import TestClient

from gateway.auth import Authenticator, hash_key
from gateway.cache import SemanticCache
from gateway.config import Settings
from gateway.embeddings import HashingEmbedder
from gateway.main import ChatRequest, Gateway, create_app

SPEC = ("rk-reader:acme:reader,ok-ops:acme:operator,"
        "ak-admin:acme:admin,bk-beta:beta:operator")
PROMPT = "What is the capital of France?"


def auth_settings(**kw):
    return Settings(auth_enabled=True, api_keys=SPEC, **kw)


def principal(key):
    return Authenticator.from_spec(SPEC).authenticate(key)


def run(coro):
    return asyncio.run(coro)


def client_for(settings):
    return TestClient(create_app(Gateway(settings)))


# --- key handling -----------------------------------------------------

def test_keys_are_hashed_at_rest_never_plaintext():
    auth = Authenticator.from_spec(SPEC)
    stored = [e.digest for e in auth._entries]
    assert "rk-reader" not in stored and "ak-admin" not in stored
    assert hash_key("rk-reader") in stored  # only the SHA-256 digest lives here


def test_authenticate_accepts_valid_and_rejects_wrong_or_missing():
    auth = Authenticator.from_spec(SPEC)
    p = auth.authenticate("ok-ops")
    assert p is not None and p.tenant_id == "acme" and p.role == "operator"
    assert auth.authenticate("ok-ops ") is None      # near-miss is a miss
    assert auth.authenticate("nope") is None
    assert auth.authenticate(None) is None
    assert auth.authenticate("") is None


def test_malformed_key_spec_fails_loudly_at_startup():
    import pytest
    with pytest.raises(ValueError):
        Authenticator.from_spec("keyonly")
    with pytest.raises(ValueError):
        Authenticator.from_spec("k:tenant:superuser")


# --- HTTP auth on chat -------------------------------------------------

def test_no_key_and_wrong_key_rejected_valid_key_accepted():
    c = client_for(auth_settings())
    assert c.post("/v1/chat", json={"prompt": PROMPT}).status_code == 401
    r = c.post("/v1/chat", json={"prompt": PROMPT}, headers={"x-api-key": "wrong"})
    assert r.status_code == 401 and r.json()["error"] == "unauthorized"
    r = c.post("/v1/chat", json={"prompt": PROMPT}, headers={"x-api-key": "rk-reader"})
    assert r.status_code == 200 and "Paris" in r.json()["response"]


def test_health_stays_open_when_auth_on():
    c = client_for(auth_settings())
    assert c.get("/health").status_code == 200


# --- RBAC on invalidate + metrics --------------------------------------

def test_reader_cannot_invalidate_operator_and_admin_can():
    c = client_for(auth_settings())
    c.post("/v1/chat", json={"prompt": PROMPT}, headers={"x-api-key": "rk-reader"})
    r = c.post("/v1/cache/invalidate", json={"all": True},
               headers={"x-api-key": "rk-reader"})
    assert r.status_code == 403 and r.json()["error"] == "forbidden"
    r = c.post("/v1/cache/invalidate", json={"all": True},
               headers={"x-api-key": "ok-ops"})
    assert r.status_code == 200 and r.json()["invalidated"] == 1
    c.post("/v1/chat", json={"prompt": PROMPT}, headers={"x-api-key": "rk-reader"})
    r = c.post("/v1/cache/invalidate", json={"all": True},
               headers={"x-api-key": "ak-admin"})
    assert r.status_code == 200 and r.json()["invalidated"] == 1
    # and no key at all is a 401, not a 403
    assert c.post("/v1/cache/invalidate", json={"all": True}).status_code == 401


def test_metrics_requires_admin():
    c = client_for(auth_settings())
    assert c.get("/metrics").status_code == 401
    assert c.get("/metrics", headers={"x-api-key": "rk-reader"}).status_code == 403
    assert c.get("/metrics", headers={"x-api-key": "ok-ops"}).status_code == 403
    r = c.get("/metrics", headers={"x-api-key": "ak-admin"})
    assert r.status_code == 200 and r.json()["auth_enabled"] is True


def test_operator_invalidation_is_scoped_to_own_tenant():
    gw = Gateway(auth_settings())
    c = TestClient(create_app(gw))
    c.post("/v1/chat", json={"prompt": PROMPT}, headers={"x-api-key": "rk-reader"})
    # beta tenant caches the same prompt under its own tenant boundary
    run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("bk-beta")))
    assert gw.cache.stats()["entries"] == 2
    r = c.post("/v1/cache/invalidate", json={"all": True},
               headers={"x-api-key": "ok-ops"})  # acme operator
    assert r.json()["invalidated"] == 1            # only acme's entry
    assert gw.cache.get(PROMPT, tenant_id="beta") is not None
    r = c.post("/v1/cache/invalidate", json={"all": True},
               headers={"x-api-key": "ak-admin"})  # admin spans tenants
    assert r.json()["invalidated"] == 1


# --- tenant cache isolation ---------------------------------------------

def test_tenant_a_cache_entry_is_invisible_to_tenant_b_identical_prompt():
    cache = SemanticCache(HashingEmbedder())
    cache.put(PROMPT, "Tenant A answer.", "mock-primary", tenant_id="acme")
    # identical prompt, other tenant: must be a miss, not A's answer
    assert cache.get(PROMPT, tenant_id="beta") is None
    hit = cache.get(PROMPT, tenant_id="acme")
    assert hit is not None and hit.response == "Tenant A answer."


def test_tenant_isolation_end_to_end_through_gateway():
    gw = Gateway(auth_settings())
    s1, b1, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("rk-reader")))
    assert s1 == 200 and b1["cache_hit"] is False
    calls = gw.providers[0].calls
    # beta asks the IDENTICAL prompt: no cross-tenant hit, provider runs again
    s2, b2, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("bk-beta")))
    assert s2 == 200 and b2["cache_hit"] is False
    assert gw.providers[0].calls == calls + 1
    # acme again: its own entry hits
    s3, b3, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("rk-reader")))
    assert s3 == 200 and b3["cache_hit"] is True


def test_tenant_isolation_survives_persistence(tmp_path):
    db = tmp_path / "cache.db"
    SemanticCache(HashingEmbedder(), store_path=str(db)).put(
        PROMPT, "Tenant A answer.", "mock-primary", tenant_id="acme")
    restarted = SemanticCache(HashingEmbedder(), store_path=str(db))
    assert restarted.get(PROMPT, tenant_id="beta") is None
    assert restarted.get(PROMPT, tenant_id="acme") is not None


# --- per-tenant quota ----------------------------------------------------

def test_tenant_quota_exceeded_returns_429_and_other_tenant_unaffected():
    gw = Gateway(auth_settings(tenant_quota_capacity=2,
                               tenant_quota_refill_per_s=0.01,
                               rate_capacity=100, rate_refill_per_s=100.0))
    codes = []
    for i in range(3):
        s, b, _ = run(gw.handle_chat(
            ChatRequest(prompt=f"quota probe {i} for acme"), principal("rk-reader")))
        codes.append((s, b.get("error")))
    assert codes[0][0] == 200 and codes[1][0] == 200
    assert codes[2] == (429, "tenant_quota_exceeded")
    # a different tenant has its own budget: still served
    s, b, _ = run(gw.handle_chat(
        ChatRequest(prompt="quota probe for beta"), principal("bk-beta")))
    assert s == 200


def test_quota_is_per_tenant_not_per_client():
    """Two different clients (keys) of the SAME tenant share one quota —
    that is what makes it a quota and not the per-client rate limit."""
    gw = Gateway(auth_settings(tenant_quota_capacity=2,
                               tenant_quota_refill_per_s=0.01,
                               rate_capacity=100, rate_refill_per_s=100.0))
    s1, _, _ = run(gw.handle_chat(ChatRequest(prompt="shared budget 1"), principal("rk-reader")))
    s2, _, _ = run(gw.handle_chat(ChatRequest(prompt="shared budget 2"), principal("ok-ops")))
    s3, b3, _ = run(gw.handle_chat(ChatRequest(prompt="shared budget 3"), principal("rk-reader")))
    assert (s1, s2) == (200, 200)
    assert s3 == 429 and b3["error"] == "tenant_quota_exceeded"


def test_stream_rejected_without_key_when_auth_on():
    gw = Gateway(auth_settings())

    async def go():
        return [ev async for ev in gw.handle_chat_stream(ChatRequest(prompt=PROMPT))]
    events = run(go())
    assert events == [{"event": "error", "error": "unauthorized"}]


# --- default-off behaviour -------------------------------------------------

def test_auth_disabled_by_default_is_the_old_gateway():
    gw = Gateway(Settings())
    assert gw.auth is None and gw.quota is None
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT)))
    assert s == 200 and b["cache_hit"] is False
    c = TestClient(create_app(Gateway(Settings())))
    assert c.get("/metrics").status_code == 200  # open, as before
    assert c.post("/v1/cache/invalidate", json={"all": True}).status_code == 200


# --- quota charging rule (D11 revised 2026-12-15): hits are free ---------

def _quota_gw():
    return Gateway(auth_settings(tenant_quota_capacity=2,
                                 tenant_quota_refill_per_s=0.01,
                                 rate_capacity=100, rate_refill_per_s=100.0))


def test_cache_hits_do_not_consume_tenant_quota():
    gw = _quota_gw()
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("rk-reader")))
    assert s == 200 and b["cache_hit"] is False          # miss: charge 1
    for _ in range(3):                                    # hits: free, unlimited
        s, b, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("rk-reader")))
        assert s == 200 and b["cache_hit"] is True
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt="capital of Japan?"), principal("rk-reader")))
    assert s == 200 and b["cache_hit"] is False           # miss: charge 2 (budget spent)
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt="boiling point of water?"), principal("rk-reader")))
    assert s == 429 and b["error"] == "tenant_quota_exceeded"
    # ...and the cached answer is STILL served free after exhaustion
    s, b, _ = run(gw.handle_chat(ChatRequest(prompt=PROMPT), principal("rk-reader")))
    assert s == 200 and b["cache_hit"] is True


def test_stream_hits_are_free_and_misses_charge_quota():
    gw = _quota_gw()

    async def stream(prompt):
        return [ev async for ev in gw.handle_chat_stream(
            ChatRequest(prompt=prompt), principal("rk-reader"))]
    evs = run(stream(PROMPT))
    assert evs[-1]["event"] == "done" and evs[-1]["cache_hit"] is False   # charge 1
    evs = run(stream("capital of Japan?"))
    assert evs[-1]["event"] == "done"                                     # charge 2
    evs = run(stream(PROMPT))                                             # hit: free
    assert evs[-1]["event"] == "done" and evs[-1]["cache_hit"] is True
    evs = run(stream("boiling point of water?"))                          # miss: no budget
    assert evs[-1]["event"] == "error" and evs[-1]["error"] == "tenant_quota_exceeded"
