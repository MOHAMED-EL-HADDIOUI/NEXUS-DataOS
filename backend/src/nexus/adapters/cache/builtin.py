"""Built-in SqlCache: in-memory (+Redis if available) + pgvector semantic match stub (spec §14)."""

from __future__ import annotations

import hashlib
import time

from nexus.ports import CachedPlan, CacheKey


def permission_fingerprint(roles: list[str], col_policies: dict | None = None) -> str:
    raw = ",".join(sorted(roles)) + "|" + str(sorted((col_policies or {}).items()))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def semantic_hash(question: str) -> str:
    return hashlib.sha256(question.strip().lower().encode()).hexdigest()[:16]


class InMemorySqlCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[CachedPlan, float]] = {}

    def _k(self, key: CacheKey) -> str:
        return "|".join(
            [
                key.semantic_hash,
                key.connection_id,
                key.permission_fingerprint,
                key.semantic_version,
                key.schema_version,
            ]
        )

    async def get(self, key: CacheKey) -> CachedPlan | None:
        item = self._store.get(self._k(key))
        if not item:
            return None
        val, exp = item
        if exp < time.time():
            del self._store[self._k(key)]
            return None
        return val

    async def put(self, key: CacheKey, value: CachedPlan, ttl_s: int) -> None:
        self._store[self._k(key)] = (value, time.time() + ttl_s)

    async def invalidate(self, *, connection_id: str, tables: list[str]) -> int:
        n = 0
        for k in list(self._store):
            if connection_id in k:
                del self._store[k]
                n += 1
        return n

    async def clear(self) -> int:
        """Drop all entries (semantic/schema version bump, spec §14)."""
        n = len(self._store)
        self._store.clear()
        return n
