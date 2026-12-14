"""Component 4: streaming — SSE events, cache semantics for streams.

Decided semantics (ROADMAP): a hit streams the cached answer in chunks;
a miss streams provider tokens and caches ONLY the completed response;
a mid-stream failure caches nothing.
"""
import asyncio

from gateway.config import Settings
from gateway.main import ChatRequest, Gateway


def collect(gw, prompt, client="stream-test"):
    async def go():
        return [ev async for ev in gw.handle_chat_stream(
            ChatRequest(prompt=prompt, client_id=client))]
    return asyncio.run(go())


def tokens_text(events):
    return "".join(e["text"] for e in events if e["event"] == "token")


def test_stream_tokens_join_to_full_response_and_done_event():
    gw = Gateway(Settings())
    events = collect(gw, "What is the capital of France?")
    assert tokens_text(events) == "Paris is the capital of France."
    done = events[-1]
    assert done["event"] == "done" and done["cache_hit"] is False
    assert done["provider"] == "mock-primary"
    assert done["ttft_ms"] <= done["latency_ms"]


def test_second_stream_is_a_cache_hit_and_provider_not_called_again():
    gw = Gateway(Settings())
    p = "What is the status of order ORD-1001?"
    collect(gw, p)
    calls_after_first = gw.providers[0].calls
    events = collect(gw, p)
    done = events[-1]
    assert done["cache_hit"] is True
    assert gw.providers[0].calls == calls_after_first
    assert "ORD-1001" in tokens_text(events)


def test_mid_stream_failure_caches_nothing():
    gw = Gateway(Settings())
    events = collect(gw, "status of order ORD-2002 please __fail_mid__")
    assert events[-1]["event"] == "error"
    assert events[-1]["partial_tokens"] == 2
    # nothing cached: a plain request afterwards must call the provider
    assert gw.cache.get("status of order ORD-2002 please __fail_mid__") is None


def test_stream_fallback_before_first_chunk():
    from gateway.providers import ProviderChain, CircuitBreaker, MockProvider, ProviderError

    class DeadProvider:
        name = "dead-primary"
        calls = 0
        failures = 0

        async def stream(self, prompt):
            self.calls += 1
            raise ProviderError("dead before first chunk")
            yield  # pragma: no cover — makes this an async generator

        def cost_usd(self, result):
            return 0.0

    gw = Gateway(Settings())
    gw.providers = [DeadProvider(), MockProvider("mock-secondary", latency_s=0.01)]
    gw.chain = ProviderChain(gw.providers, CircuitBreaker(3, 30))
    events = collect(gw, "What is the capital of France?")
    assert events[-1]["event"] == "done"
    assert events[-1]["provider"] == "mock-secondary"
    assert tokens_text(events) == "Paris is the capital of France."


def test_stream_via_http_sse():
    from fastapi.testclient import TestClient
    from gateway.main import create_app
    client = TestClient(create_app())
    with client.stream("POST", "/v1/chat/stream",
                       json={"prompt": "What does WMS stand for?",
                             "client_id": "sse-test"}) as r:
        body = "".join(r.iter_text())
    assert "event: token" in body
    assert "event: done" in body
    # a real client joins the token payloads; the phrase spans chunks
    import json as _json
    text = "".join(_json.loads(line[6:])["text"]
                   for line in body.splitlines()
                   if line.startswith("data: ") and '"text"' in line)
    assert text == "WMS stands for Warehouse Management System."
