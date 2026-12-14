"""Authentication, tenants and RBAC (component 5).

Design (Huyen, *Designing ML Systems* ch.7 — operations: a serving system
needs access control and per-consumer accounting before it is production;
Kleppmann, *DDIA* ch.3 — derived/secret material is stored in a form that
is useless if the store leaks):

- API keys are per client. The plaintext key is shown to the client once
  (out of band); the gateway stores only its SHA-256 digest. A database
  or config dump therefore never contains a usable credential.
- Lookup compares digests with ``hmac.compare_digest`` (constant-time)
  against every configured entry, so response timing does not reveal
  how much of a guessed key was right.
- Every key binds three things: a ``client_id`` (who is calling, the
  existing per-client rate-limit/telemetry identity), a ``tenant_id``
  (the isolation boundary: cache entries and quotas are per tenant) and
  a ``role`` (what the key may do).

Roles (least privilege, Huyen ch.7 — separate the people/systems that
*use* a model service from the ones that *operate* it):

    reader    POST /v1/chat, POST /v1/chat/stream
    operator  reader + POST /v1/cache/invalidate (own tenant)
    admin     operator + GET /metrics, cross-tenant invalidation

``/health`` stays unauthenticated: it is a liveness probe and carries
no tenant data.

Config format (GW_API_KEYS), comma-separated entries::

    <plaintext-key>:<tenant_id>:<role>[:<client_id>]

``client_id`` defaults to ``<tenant_id>-<role>`` when omitted. Parsing a
malformed entry is a hard error at startup — a gateway that silently
drops a mis-typed key locks a client out with no signal, and one that
silently accepts it is worse.
"""
from __future__ import annotations
import hashlib
import hmac
from dataclasses import dataclass

ROLES = ("reader", "operator", "admin")
# role -> minimum role rank required; higher rank includes lower rights
_RANK = {r: i for i, r in enumerate(ROLES)}

# endpoint -> minimum role
ENDPOINT_MIN_ROLE = {
    "chat": "reader",
    "invalidate": "operator",
    "metrics": "admin",
}


def hash_key(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Principal:
    client_id: str
    tenant_id: str
    role: str

    def allows(self, endpoint: str) -> bool:
        return _RANK[self.role] >= _RANK[ENDPOINT_MIN_ROLE[endpoint]]


@dataclass(frozen=True)
class _KeyEntry:
    digest: str
    principal: Principal


class Authenticator:
    """Hashed-key store + constant-time verification."""

    def __init__(self, entries: list[_KeyEntry]):
        self._entries = entries

    @classmethod
    def from_spec(cls, spec: str) -> "Authenticator":
        entries: list[_KeyEntry] = []
        for raw in (spec or "").split(","):
            raw = raw.strip()
            if not raw:
                continue
            parts = raw.split(":")
            if len(parts) not in (3, 4):
                raise ValueError(
                    f"GW_API_KEYS entry must be key:tenant:role[:client_id], got {raw!r}")
            key, tenant, role = parts[0], parts[1], parts[2]
            if not key or not tenant:
                raise ValueError(f"GW_API_KEYS entry has empty key/tenant: {raw!r}")
            if role not in ROLES:
                raise ValueError(f"GW_API_KEYS role must be one of {ROLES}, got {role!r}")
            client_id = parts[3] if len(parts) == 4 and parts[3] else f"{tenant}-{role}"
            entries.append(_KeyEntry(
                digest=hash_key(key),
                principal=Principal(client_id=client_id, tenant_id=tenant, role=role)))
        return cls(entries)

    def authenticate(self, presented: str | None) -> Principal | None:
        """Return the Principal for a presented plaintext key, else None.

        Every configured digest is compared (no early exit on match
        position) so timing does not leak which entry matched.
        """
        if not presented:
            return None
        digest = hash_key(presented)
        found: Principal | None = None
        for e in self._entries:
            if hmac.compare_digest(digest, e.digest):
                found = e.principal
        return found

    def __len__(self) -> int:
        return len(self._entries)
