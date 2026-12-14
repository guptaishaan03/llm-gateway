"""Providers, fallback chain, and circuit breaker.

Providers are interchangeable behind one interface so the gateway can route
across real APIs (OpenAI/Anthropic/local) — v1 ships deterministic mock
providers so the bench, evals, and load tests run with no keys and no spend.
A mock failure is triggered by the token __fail__ in the prompt, which lets
tests exercise fallback/breaker paths deterministically.

Circuit breaker (DDIA ch.8 — dealing with partial failures): after N
consecutive failures a provider is taken out of rotation for a cooldown, so
a dead provider costs one fast rejection, not a timeout per request.
"""
from __future__ import annotations
import asyncio, time
from dataclasses import dataclass

class ProviderError(Exception):
    pass

_KNOWLEDGE = [
    (("capital", "france"), "Paris is the capital of France."),
    (("capital", "japan"), "Tokyo is the capital of Japan."),
    (("2", "+", "2"), "2 + 2 = 4."),
    (("boil", "water"), "Water boils at 100 degrees Celsius at sea level."),
    (("photosynthesis",), "Photosynthesis is how plants convert sunlight, water, and carbon dioxide into oxygen and glucose."),
]

@dataclass
class ProviderResult:
    text: str
    provider: str
    input_tokens: int
    output_tokens: int
    latency_ms: float

def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


# --- Supply-chain ops responder (P2 target lane) ---------------------------
# Deterministic per-entity answers: the same order/shipment/SKU always gets
# the same answer (derived from a hash of its ID), different entities get
# different answers. This is what makes the entity-guarded cache testable:
# a wrong cache hit is *visible* as the wrong entity's status.
import hashlib as _hashlib
from .entities import entity_signature as _sig

_OPS_STATUSES = ["Processing at origin warehouse", "In transit",
                 "Out for delivery", "Delayed at regional hub", "Delivered"]
_OPS_KNOWLEDGE = [
    (("tms", "stand"), "TMS stands for Transportation Management System."),
    (("wms", "stand"), "WMS stands for Warehouse Management System."),
    (("bill of lading",), "A bill of lading is the carrier contract and receipt for a shipment, listing goods, origin, and destination."),
    (("cross-dock",), "Cross-docking moves goods directly from inbound to outbound transport with minimal warehouse storage time."),
    (("3pl",), "A 3PL is a third-party logistics provider that handles warehousing, fulfilment, or transport for a shipper."),
    (("lead time",), "Lead time is the elapsed time between placing an order and receiving it."),
]

def _hash_int(text: str) -> int:
    return int(_hashlib.md5(text.encode()).hexdigest()[:6], 16)

def ops_response(prompt: str) -> str | None:
    low = prompt.lower()
    sig = _sig(prompt)
    entity = sig[0] if sig else None
    for keys, answer in _OPS_KNOWLEDGE:
        if all(k in low for k in keys):
            return answer
    if entity and entity.startswith("ORD") and ("status" in low or "where" in low or "track" in low):
        status = _OPS_STATUSES[_hash_int(entity) % len(_OPS_STATUSES)]
        return f"Order {entity}: status is {status}."
    if entity and (entity.startswith("SHP") or entity.startswith("TRK")) and ("status" in low or "where" in low or "track" in low):
        status = _OPS_STATUSES[_hash_int(entity) % len(_OPS_STATUSES)]
        return f"Shipment {entity}: status is {status}."
    if entity and ("eta" in low or "arrive" in low or "delivery" in low or "when" in low):
        days = 1 + _hash_int(entity + "eta") % 6
        return f"{entity}: estimated delivery in {days} business days."
    if entity and entity.startswith("SKU") and ("stock" in low or "inventory" in low or "available" in low or "how many" in low):
        qty = _hash_int(entity) % 500
        return f"SKU {entity}: {qty} units available in warehouse stock."
    if entity and entity.startswith("PO") and ("status" in low or "approved" in low):
        state = "approved" if _hash_int(entity) % 2 == 0 else "pending approval"
        return f"Purchase order {entity}: {state}."
    if "create order" in low or "place order" in low or "new order" in low:
        oid = f"ORD-{1000 + _hash_int(low) % 9000}"
        return f"Order entry confirmed: created order {oid} and sent it to the warehouse queue."
    return None

def _word_chunks(text: str) -> list[str]:
    """Split into word-sized chunks, spaces kept on the following word,
    so ''.join(chunks) == text exactly."""
    words = text.split(" ")
    return [w if i == 0 else " " + w for i, w in enumerate(words)]


class MockProvider:
    # price per 1k tokens (in, out) — illustrative, used for cost telemetry
    PRICES = {"mock-primary": (0.002, 0.006), "mock-secondary": (0.001, 0.003)}

    def __init__(self, name: str, latency_s: float = 0.02):
        self.name = name
        self.latency_s = latency_s
        self.calls = 0
        self.failures = 0

    def _respond(self, prompt: str) -> str:
        low = prompt.lower()
        text = ops_response(prompt)
        if text is None:
            for keys, answer in _KNOWLEDGE:
                if all(k in low for k in keys):
                    text = answer
                    break
        if text is None:
            text = f"[{self.name}] Deterministic response to: {prompt.strip()[:120]}"
        return text

    async def complete(self, prompt: str) -> ProviderResult:
        self.calls += 1
        start = time.perf_counter()
        await asyncio.sleep(self.latency_s)
        if "__fail__" in prompt:
            self.failures += 1
            raise ProviderError(f"{self.name}: simulated provider failure")
        text = self._respond(prompt)
        return ProviderResult(
            text=text, provider=self.name,
            input_tokens=estimate_tokens(prompt),
            output_tokens=estimate_tokens(text),
            latency_ms=(time.perf_counter() - start) * 1000)

    async def stream(self, prompt: str):
        """Yield the response in word chunks (component 4). __fail__
        fails before the first chunk; __fail_mid__ fails after two
        chunks — the mid-stream failure a gateway must never cache."""
        self.calls += 1
        await asyncio.sleep(self.latency_s)
        if "__fail__" in prompt and "__fail_mid__" not in prompt:
            self.failures += 1
            raise ProviderError(f"{self.name}: simulated provider failure")
        parts = _word_chunks(self._respond(prompt))
        for i, part in enumerate(parts):
            if "__fail_mid__" in prompt and i == 2:
                self.failures += 1
                raise ProviderError(f"{self.name}: simulated mid-stream failure")
            yield part
            await asyncio.sleep(0.005)

    def cost_usd(self, result: ProviderResult) -> float:
        pin, pout = self.PRICES.get(self.name, (0.002, 0.006))
        return (result.input_tokens * pin + result.output_tokens * pout) / 1000.0

class CircuitBreaker:
    def __init__(self, fail_threshold: int = 3, reset_s: float = 30.0):
        self.fail_threshold = fail_threshold
        self.reset_s = reset_s
        self._fails: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}

    def is_open(self, provider: str) -> bool:
        opened = self._opened_at.get(provider)
        if opened is None:
            return False
        if time.monotonic() - opened >= self.reset_s:
            del self._opened_at[provider]
            self._fails[provider] = 0
            return False
        return True

    def record_success(self, provider: str) -> None:
        self._fails[provider] = 0

    def record_failure(self, provider: str) -> None:
        self._fails[provider] = self._fails.get(provider, 0) + 1
        if self._fails[provider] >= self.fail_threshold:
            self._opened_at[provider] = time.monotonic()

class ProviderChain:
    """Try providers in order; skip open breakers; fall back on error."""
    def __init__(self, providers: list[MockProvider], breaker: CircuitBreaker):
        self.providers = providers
        self.breaker = breaker
        self.fallbacks = 0
        self.last_stream_provider: str | None = None

    async def complete(self, prompt: str) -> ProviderResult:
        last_err: Exception | None = None
        for i, p in enumerate(self.providers):
            if self.breaker.is_open(p.name):
                continue
            try:
                result = await p.complete(prompt)
                self.breaker.record_success(p.name)
                if i > 0:
                    self.fallbacks += 1
                return result
            except ProviderError as e:
                self.breaker.record_failure(p.name)
                last_err = e
        raise ProviderError(f"all providers failed: {last_err}")

    async def stream(self, prompt: str):
        """Stream from the first healthy provider. Fallback is only
        possible BEFORE the first chunk: once tokens have flowed, a
        failure propagates (the client already holds a partial answer)
        and the caller must not cache the partial text. The serving
        provider's name lands on last_stream_provider."""
        last_err: Exception | None = None
        for i, p in enumerate(self.providers):
            if self.breaker.is_open(p.name):
                continue
            try:
                gen = p.stream(prompt)
                first = await gen.__anext__()
            except StopAsyncIteration:
                continue
            except ProviderError as e:
                self.breaker.record_failure(p.name)
                last_err = e
                continue
            self.last_stream_provider = p.name
            if i > 0:
                self.fallbacks += 1
            try:
                yield first
                async for chunk in gen:
                    yield chunk
            except ProviderError:
                self.breaker.record_failure(p.name)
                raise
            self.breaker.record_success(p.name)
            return
        raise ProviderError(f"all providers failed: {last_err}")


# --- Cascade tiers (SPEC_V4 item 4) ---------------------------------------
# A cheap tier and an expensive tier, FrugalGPT/RouteLLM style: try cheap,
# escalate when its confidence is low. The tiers are MOCKS: the cheap
# tier's competence boundary and confidence are deterministic functions of
# prompt features (multi-entity, long, action, or off-distribution prompts
# are hard for it), published here so the bench measures the ROUTING
# POLICY, not a fantasy about real model quality. Confidence is calibrated
# by construction against the same boundary — stated plainly, per spec §13.
from .intents import intent_of as _intent_of

def cheap_confidence(prompt: str) -> float:
    sig = _sig(prompt)
    intent = _intent_of(prompt)
    if len(sig) > 1:
        return 0.30   # multi-entity comparison: cheap tier garbles these
    if len(prompt) > 180:
        return 0.40   # long incident-style prompts
    if intent == "order_entry":
        return 0.35   # side-effecting actions: never trust the cheap tier
    if intent == "generic":
        return 0.20   # off-distribution
    if intent == "knowledge" and not sig:
        return 0.45   # knowledge without a known topic anchor
    return 0.90 + (_hash_int(prompt) % 10) / 100.0

class MockCheapProvider:
    """Cheap tier: fast and inexpensive; answers correctly only inside
    its competence boundary (confidence >= 0.5), otherwise returns a
    plausible-but-wrong generic answer, the way a small model does."""
    PRICES = {"mock-cheap": (0.0004, 0.0012)}
    name = "mock-cheap"

    def __init__(self, latency_s: float = 0.01):
        self.latency_s = latency_s
        self.calls = 0
        self.failures = 0

    async def complete(self, prompt: str) -> ProviderResult:
        self.calls += 1
        start = time.perf_counter()
        await asyncio.sleep(self.latency_s)
        if cheap_confidence(prompt) >= 0.5:
            text = ops_response(prompt)
            if text is None:
                text = f"[{self.name}] Deterministic response to: {prompt.strip()[:120]}"
        else:
            text = (f"[{self.name}] Based on the available information, the shipment is "
                    f"being processed and should arrive soon; please check again later.")
        return ProviderResult(
            text=text, provider=self.name,
            input_tokens=estimate_tokens(prompt), output_tokens=estimate_tokens(text),
            latency_ms=(time.perf_counter() - start) * 1000)

    def cost_usd(self, result: ProviderResult) -> float:
        pin, pout = self.PRICES[self.name]
        return (result.input_tokens * pin + result.output_tokens * pout) / 1000.0


# --- Real provider: Groq, via the user's connector (component 3) ----------
# The API key never enters this process. The provider shells out to the
# Groq connector's helper (groq_chat.py), which attaches the vault-held
# credential through the surrogate exchange — the sanctioned credential
# path on this machine. A production deployment swaps the subprocess
# bridge for a direct SDK client with the key in a secrets manager,
# behind this same complete() interface. Cost telemetry reports $0:
# the connected key is on Groq's free tier (~30 req/min, ~1k req/day),
# which is also why the mock chain stays the bench path — published
# numbers remain reproducible without spending the daily quota.
import os as _os, sys as _sys
GROQ_HELPER = _os.path.expanduser(
    "~/workspace/custom-connectors/custom.groq/bin/groq_chat.py")

class GroqProvider:
    PRICES = {"groq": (0.0, 0.0)}   # free tier — see note above
    name = "groq"

    def __init__(self, model: str = "openai/gpt-oss-120b", runner=None,
                 timeout_s: float = 120.0):
        self.model = model
        self.calls = 0
        self.failures = 0
        self.timeout_s = timeout_s
        self._runner = runner        # injectable for tests: async (prompt) -> str

    async def _helper_runner(self, prompt: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            _sys.executable, GROQ_HELPER, "--model", self.model,
            "--prompt", prompt,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(proc.communicate(),
                                              timeout=self.timeout_s)
        except asyncio.TimeoutError:
            proc.kill()
            raise ProviderError(f"groq: helper timed out after {self.timeout_s}s")
        if proc.returncode != 0:
            raise ProviderError(
                f"groq: helper exited {proc.returncode}: "
                f"{err.decode(errors='replace')[-300:]}")
        return out.decode(errors="replace").strip()

    async def complete(self, prompt: str) -> ProviderResult:
        self.calls += 1
        start = time.perf_counter()
        try:
            text = await (self._runner or self._helper_runner)(prompt)
        except ProviderError:
            self.failures += 1
            raise
        except Exception as e:
            self.failures += 1
            raise ProviderError(f"groq: {e}") from e
        if not text or not text.strip():
            self.failures += 1
            raise ProviderError("groq: empty response")
        text = text.strip()
        return ProviderResult(
            text=text, provider=self.name,
            input_tokens=estimate_tokens(prompt),
            output_tokens=estimate_tokens(text),
            latency_ms=(time.perf_counter() - start) * 1000)

    def cost_usd(self, result: ProviderResult) -> float:
        return 0.0

    async def stream(self, prompt: str):
        """The connector helper returns whole completions, so the Groq
        path streams gateway-side chunks of the finished text. Stated
        plainly: TTFT on this path includes the full completion time;
        the mock path is where streaming timing is benched."""
        result = await self.complete(prompt)
        for part in _word_chunks(result.text):
            yield part
