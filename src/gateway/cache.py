"""Semantic cache: cosine-similarity lookup over embedded prompts.

Design (Kleppmann, DDIA ch.3 — storage/retrieval trade-offs; Huyen,
Designing ML Systems ch.6 — inference caching): exact-match caching misses
paraphrases; semantic caching trades a small false-hit risk (bounded by the
similarity threshold + TTL) for a large hit rate on agent traffic, which is
highly repetitive. LRU eviction bounds memory; TTL bounds staleness.
"""
from __future__ import annotations
import time
from collections import OrderedDict
from dataclasses import dataclass
from .embeddings import Embedder, cosine
from .entities import entity_signature
from .intents import intent_of

@dataclass
class CacheEntry:
    prompt: str
    embedding: list[float]
    response: str
    provider: str
    created_at: float
    signature: tuple[str, ...] = ()
    intent: str = "generic"
    hits: int = 0

class SemanticCache:
    def __init__(self, embedder: Embedder, threshold: float = 0.82,
                 max_entries: int = 512, ttl_s: float = 3600.0,
                 entity_guard: bool = True, intent_partition: bool = False):
        self.embedder = embedder
        self.threshold = threshold
        self.max_entries = max_entries
        self.ttl_s = ttl_s
        # entity_guard=False exists ONLY as the bench's unguarded control
        # arm (SPEC_V3 §5.1); production default is True.
        self.entity_guard = entity_guard
        # intent_partition: partition key becomes (signature, intent) —
        # shipped only if the v3 bench measures guarded NH-intent > 0.
        self.intent_partition = intent_partition
        self._store: "OrderedDict[str, CacheEntry]" = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.invalidations = 0

    def get(self, prompt: str) -> CacheEntry | None:
        if intent_of(prompt) == "order_entry":
            # Side-effecting creations are never served from cache: a repeat
            # order prompt is a NEW order, and a cached confirmation would
            # hand back another order's ID (found by the v3 pass^k gate).
            self.misses += 1
            return None
        emb = self.embedder.embed(prompt)
        sig = entity_signature(prompt)
        intent = intent_of(prompt)
        now = time.time()
        best, best_sim = None, -1.0
        for key, entry in list(self._store.items()):
            if now - entry.created_at > self.ttl_s:
                del self._store[key]
                continue
            if self.entity_guard and entry.signature != sig:
                continue  # entity guard: never serve another entity's answer
            if self.intent_partition and entry.intent != intent:
                continue  # intent partition: never serve another intent's answer
            sim = cosine(emb, entry.embedding)
            if sim > best_sim:
                best, best_sim = entry, sim
        if best is not None and best_sim >= self.threshold:
            best.hits += 1
            self.hits += 1
            self._store.move_to_end(best.prompt)
            return best
        self.misses += 1
        return None

    def put(self, prompt: str, response: str, provider: str) -> None:
        if intent_of(prompt) == "order_entry":
            return  # see get(): creations are not cacheable
        self._store[prompt] = CacheEntry(
            prompt=prompt, embedding=self.embedder.embed(prompt),
            response=response, provider=provider, created_at=time.time(),
            signature=entity_signature(prompt), intent=intent_of(prompt))
        self._store.move_to_end(prompt)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def invalidate(self, entity_type: str | None = None, all_entries: bool = False) -> int:
        """Semantic invalidation (v3 item 3 / OpsGraph B4): drop cached
        answers when the world changes — a business rule in the caller's
        Context Layer was republished, so answers computed under the old
        rule must never be served again. Scope: one entity type
        (ORD, SHP, PO, SKU, INV, TRK) or everything. Returns the number
        of entries removed."""
        if all_entries:
            n = len(self._store)
            self._store.clear()
            self.invalidations += n
            return n
        if not entity_type:
            return 0
        prefix = entity_type.upper() + "-"
        doomed = [k for k, e in self._store.items()
                  if any(sig.startswith(prefix) for sig in e.signature)]
        for k in doomed:
            del self._store[k]
        self.invalidations += len(doomed)
        return len(doomed)

    def stats(self) -> dict:
        total = self.hits + self.misses
        return {"entries": len(self._store), "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "invalidations": self.invalidations,
                "threshold": self.threshold}
