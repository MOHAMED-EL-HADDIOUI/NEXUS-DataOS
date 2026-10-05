"""Phase-5 adapters behind ports (spec §6.3). Built-ins are default.

Each adapter exposes: capability discovery, health check, timeouts, typed
responses/errors, version metadata, and graceful degradation to the built-in
fallback. The external repos (Hydra/EchoGraph/CacheMind/Aegis) are NOT present:
these adapters document the contract and degrade honestly. Never pretend the
integration exists — see .degraded in health output.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

ADAPTER_VERSION = "1"


class AdapterError(Exception):
    """Typed adapter failure. category: timeout|unavailable|contract|internal."""

    def __init__(self, adapter: str, category: str, message: str) -> None:
        self.adapter = adapter
        self.category = category
        super().__init__(f"[{adapter}:{category}] {message}")


class AdapterBase:
    """Shared contract surface: describe, health, version, timed delegation."""

    name = "base"
    version = ADAPTER_VERSION
    timeout_s = 10.0

    def __init__(self, fallback: Any = None) -> None:
        self.fallback = fallback

    def capabilities(self) -> dict[str, Any]:
        return {
            "adapter": self.name,
            "version": self.version,
            "external_repo_mounted": False,
            "degraded": self.fallback is not None,
        }

    async def health(self) -> dict[str, Any]:
        t0 = time.time()
        ok = self.fallback is not None
        return {
            "adapter": self.name,
            "version": self.version,
            "ok": ok,
            "degraded": True,
            "latency_ms": int((time.time() - t0) * 1000),
            "note": "Adapter contract prepared; external integration pending repository access.",
        }

    async def _with_timeout(self, coro: Any, op: str) -> Any:
        try:
            return await asyncio.wait_for(coro, timeout=self.timeout_s)
        except TimeoutError:
            raise AdapterError(self.name, "timeout", f"{op} exceeded {self.timeout_s}s") from None

    def _require_fallback(self, op: str) -> Any:
        if self.fallback is None:
            raise AdapterError(self.name, "unavailable", f"{op}: no fallback configured and external repo not mounted")
        return self.fallback


class HydraAdapter(AdapterBase):
    """ModelGateway via Hydra repo. Falls back to builtin router until repo is mounted at /repos/hydra."""

    name = "hydra"

    def capabilities(self) -> dict[str, Any]:
        return {**super().capabilities(), "operations": ["complete"], "model_routing": "external-when-mounted"}

    async def health(self) -> dict[str, Any]:
        base = await super().health()
        import os

        mounted = os.path.isdir("/repos/hydra")
        base["external_repo_mounted"] = mounted
        base["ok"] = mounted or self.fallback is not None
        return base

    async def complete(self, req: Any) -> Any:
        fb = self._require_fallback("complete")
        return await self._with_timeout(fb.complete(req), "complete")


class EchoGraphAdapter(AdapterBase):
    name = "echograph"

    def capabilities(self) -> dict[str, Any]:
        return {**super().capabilities(), "operations": ["record", "lineage"]}

    async def record(self, nodes: list[Any], edges: list[Any]) -> None:
        fb = self._require_fallback("record")
        await self._with_timeout(fb.record(nodes, edges), "record")

    async def lineage(self, node_id: str, depth: int = 5) -> dict[str, Any]:
        fb = self._require_fallback("lineage")
        return await self._with_timeout(fb.lineage(node_id, depth), "lineage")


class CacheMindAdapter(AdapterBase):
    name = "cachemind"

    def capabilities(self) -> dict[str, Any]:
        return {**super().capabilities(), "operations": ["get", "put", "invalidate"]}

    async def get(self, key: Any) -> Any:
        fb = self._require_fallback("get")
        return await self._with_timeout(fb.get(key), "get")

    async def put(self, key: Any, value: Any, ttl_s: int) -> None:
        fb = self._require_fallback("put")
        await self._with_timeout(fb.put(key, value, ttl_s), "put")

    async def invalidate(self, *, connection_id: str, tables: list[str]) -> int:
        fb = self._require_fallback("invalidate")
        return await self._with_timeout(fb.invalidate(connection_id=connection_id, tables=tables), "invalidate")


class AegisAdapter(AdapterBase):
    """PolicyEngine via Aegis-MCP repo; default deny-closed until repo mounted."""

    name = "aegis"

    def capabilities(self) -> dict[str, Any]:
        return {**super().capabilities(), "operations": ["evaluate"], "default": "deny-closed without fallback"}

    def evaluate(self, action: Any, ctx: Any) -> Any:
        if self.fallback is not None:
            return self.fallback.evaluate(action, ctx)
        from nexus.domain.models import PolicyDecision, PolicyDecisionType

        return PolicyDecision(
            decision=PolicyDecisionType.DENY,
            reason_codes=["aegis-repo-not-mounted"],
            policy_version="1",
        )
