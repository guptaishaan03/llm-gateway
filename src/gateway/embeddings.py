"""Pluggable text embedder.

Production path: swap in a transformer embedding model (sentence-transformers
or a provider embeddings API) behind this same interface. The default
HashingEmbedder is deterministic, dependency-free, and good enough for the
bench/tests: it embeds word + character-ngram features into a fixed-dim
unit vector, so paraphrases sharing vocabulary land close in cosine space.
This is a *semantic-similarity stand-in*, not a claim of transformer quality —
see ARCHITECTURE.md, decision D3, for the upgrade path and its bench gate.
"""
from __future__ import annotations
import hashlib, math, re
from typing import Protocol

_TOKEN = re.compile(r"[a-z0-9]+")

class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...

class HashingEmbedder:
    name = "hashing-384"
    def __init__(self, dim: int = 384):
        self.dim = dim

    def _add(self, vec: list[float], feature: str, weight: float) -> None:
        h = int(hashlib.md5(feature.encode()).hexdigest()[:8], 16)
        vec[h % self.dim] += weight

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _TOKEN.findall(text.lower())
        for t in tokens:
            self._add(vec, f"w:{t}", 1.0)
            for n in (3, 4):
                for i in range(max(0, len(t) - n + 1)):
                    self._add(vec, f"c:{t[i:i+n]}", 0.25)
        for a, b in zip(tokens, tokens[1:]):
            self._add(vec, f"b:{a}_{b}", 0.5)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class TransformerEmbedder:
    """Real transformer embeddings (all-MiniLM-L6-v2 via fastembed/ONNX)
    behind the same Embedder interface — the D3 upgrade path, opt-in via
    GW_EMBEDDER=transformer. Requires `pip install fastembed` and a
    one-time model download (cached under ~/.cache/fastembed_models).

    Two environment notes, both learned on this machine: (1) the broken
    bracketed-IPv6 `no_proxy` env crashes httpx during the download, so
    it is scrubbed in-process before fastembed loads; (2) vectors are
    memoised per text — the cache re-embeds stored prompts on every
    lookup, and a bench would otherwise spend its time re-embedding.
    """
    def __init__(self, model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.name = f"transformer:{model}"
        import os
        for var in ("no_proxy", "NO_PROXY"):
            if "[" in os.environ.get(var, ""):
                os.environ.pop(var, None)
        from fastembed import TextEmbedding
        cache = os.path.expanduser("~/.cache/fastembed_models")
        self._model = TextEmbedding(model, cache_dir=cache)
        self._memo: dict[str, list[float]] = {}

    def embed(self, text: str) -> list[float]:
        if text not in self._memo:
            self._memo[text] = [float(x) for x in next(iter(self._model.embed([text])))]
        return self._memo[text]

def make_embedder(name: str):
    if name == "transformer":
        return TransformerEmbedder()
    return HashingEmbedder()
