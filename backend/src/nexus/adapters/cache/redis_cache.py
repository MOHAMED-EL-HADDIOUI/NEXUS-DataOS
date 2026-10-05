"""Redis-backed SqlCache + embedding semantic match (spec §14).

Key = semantic match + connection_id + permission fingerprint + versions.
Default caches the validated SQL plan, never across permission fingerprints.
"""

from __future__ import annotations

import hashlib
import json
import math
import time

from nexus.ports import CachedPlan, CacheKey


def _embed(text: str, dim: int = 64) -> list[float]:
    vec = [0.0] * dim
    for tok in {t.strip(".,?").lower() for t in text.split() if len(t) > 2}:
        vec[int(hashlib.sha256(tok.encode()).hexdigest(), 16) % dim] += 1.0
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


def semantic_similarity(a: str, b: str) -> float:
    va, vb = _embed(a), _embed(b)
    return sum(x * y for x, y in zip(va, vb, strict=True))


class RedisSqlCache:
    """SqlCache over Redis; falls back to memory when Redis is unreachable."""

    def __init__(self, url: str = "redis://localhost:6379/0") -> None:
        self.url = url
        self._mem: dict[str, tuple[str, float]] = {}
        self._client: object | None = None

    def _client_or_none(self) -> object | None:
        if self._client is not None:
            return self._client
        try:
            import redis.asyncio as aioredis

            self._client = aioredis.from_url(self.url, socket_connect_timeout=2)
        except Exception:
            self._client = None
        return self._client

    def _k(self, key: CacheKey) -> str:
        return ":".join(
            [
                "nexus",
                "plan",
                key.semantic_hash,
                key.connection_id,
                key.permission_fingerprint,
                key.semantic_version,
                key.schema_version,
            ]
        )

    async def get(self, key: CacheKey) -> CachedPlan | None:
        client = self._client_or_none()
        raw: str | None = None
        if client is not None:
            try:
                raw = await client.get(self._k(key))  # type: ignore[union-attr]
            except Exception:
                raw = None
        if raw is None:
            item = self._mem.get(self._k(key))
            if not item:
                return None
            payload, exp = item
            if exp < time.time():
                del self._mem[self._k(key)]
                return None
            raw = payload
        obj = json.loads(raw)
        return CachedPlan(sql=obj["sql"], plan=obj.get("plan", {}))

    async def put(self, key: CacheKey, value: CachedPlan, ttl_s: int) -> None:
        payload = json.dumps({"sql": value.sql, "plan": value.plan})
        client = self._client_or_none()
        if client is not None:
            try:
                await client.setex(self._k(key), ttl_s, payload)  # type: ignore[union-attr]
            except Exception:
                pass
        self._mem[self._k(key)] = (payload, time.time() + ttl_s)

    async def invalidate(self, *, connection_id: str, tables: list[str]) -> int:
        n = 0
        for k in list(self._mem):
            if connection_id in k:
                del self._mem[k]
                n += 1
        client = self._client_or_none()
        if client is not None:
            try:
                async for k in client.scan_iter(f"nexus:plan:*:{connection_id}:*"):  # type: ignore[union-attr]
                    await client.delete(k)  # type: ignore[union-attr]
                    n += 1
            except Exception:
                pass
        return n
