"""Component 3: GroqProvider — real provider behind the chain interface.

Unit tests use an injected runner (no network, no quota). The live path
(helper subprocess -> Groq API) is exercised by loadtest/groq_smoke.py,
whose recorded output lives in results/groq_smoke.json.
"""
import asyncio
import pytest

from gateway.config import Settings
from gateway.main import Gateway
from gateway.providers import GroqProvider, ProviderError


def run(coro):
    return asyncio.run(coro)


def test_groq_provider_returns_result_from_runner():
    async def fake(prompt):
        return "Order ORD-1001: status is In transit."
    p = GroqProvider(runner=fake)
    r = run(p.complete("What is the status of order ORD-1001?"))
    assert r.provider == "groq"
    assert "ORD-1001" in r.text
    assert r.input_tokens > 0 and r.output_tokens > 0
    assert r.latency_ms >= 0
    assert p.calls == 1 and p.failures == 0
    assert p.cost_usd(r) == 0.0          # free tier, stated in BENCH.md


def test_groq_provider_failure_raises_provider_error():
    async def boom(prompt):
        raise RuntimeError("rate limited")
    p = GroqProvider(runner=boom)
    with pytest.raises(ProviderError):
        run(p.complete("anything"))
    assert p.failures == 1


def test_groq_provider_empty_response_is_an_error():
    async def empty(prompt):
        return "   "
    p = GroqProvider(runner=empty)
    with pytest.raises(ProviderError):
        run(p.complete("anything"))


def test_gateway_wires_groq_as_primary_when_configured():
    gw = Gateway(Settings(provider="groq"))
    assert isinstance(gw.providers[0], GroqProvider)
    assert gw.providers[1].name == "mock-secondary"   # fallback stays


def test_gateway_default_stays_mock():
    gw = Gateway(Settings())
    assert [p.name for p in gw.providers] == ["mock-primary", "mock-secondary"]
