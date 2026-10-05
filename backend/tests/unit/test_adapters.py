"""Phase-5 adapter contract tests: every adapter reports capability/health/version,
degrades honestly without a repo, and enforces timeouts. Uses builtin fallbacks."""

import pytest

from nexus.adapters.cache.builtin import InMemorySqlCache
from nexus.adapters.ecosystem import (
    ADAPTER_VERSION,
    AdapterError,
    AegisAdapter,
    CacheMindAdapter,
    EchoGraphAdapter,
    HydraAdapter,
)
from nexus.adapters.model_gateway.builtin import BuiltinModelGateway
from nexus.adapters.provenance.builtin import InMemoryProvenance
from nexus.ports import CachedPlan, CacheKey, ProvEdge, ProvNode


def test_capabilities_versioned_and_honest():
    for cls in (HydraAdapter, EchoGraphAdapter, CacheMindAdapter, AegisAdapter):
        caps = cls().capabilities()
        assert caps["version"] == ADAPTER_VERSION
        assert caps["degraded"] is False  # no fallback configured
        assert "external_repo_mounted" in caps


@pytest.mark.asyncio
async def test_health_reports_degraded_with_fallback():
    h = await HydraAdapter(fallback=BuiltinModelGateway()).health()
    assert h["ok"] is True and h["degraded"] is True
    assert "pending repository access" in h["note"]


@pytest.mark.asyncio
async def test_no_fallback_raises_typed_error():
    with pytest.raises(AdapterError) as ei:
        await CacheMindAdapter().get("k")
    assert ei.value.category == "unavailable"


@pytest.mark.asyncio
async def test_cachemind_delegates_to_fallback():
    mem = InMemorySqlCache()
    ad = CacheMindAdapter(fallback=mem)
    k = CacheKey(
        semantic_hash="h", connection_id="c", permission_fingerprint="f", semantic_version="1", schema_version="1"
    )
    await ad.put(k, CachedPlan(sql="SELECT 1"), 60)
    assert (await ad.get(k)).sql == "SELECT 1"
    assert await ad.invalidate(connection_id="c", tables=[]) == 1


@pytest.mark.asyncio
async def test_echograph_records_and_lineage():
    ad = EchoGraphAdapter(fallback=InMemoryProvenance())
    await ad.record([ProvNode(id="a", type="table", ref="orders")], [ProvEdge(src="a", dst="b", relation="queried_by")])
    lin = await ad.lineage("b")
    assert any(n["id"] == "a" for n in lin["nodes"])


@pytest.mark.asyncio
async def test_timeout_enforced():
    import asyncio

    class Slow:
        async def get(self, key):
            await asyncio.sleep(30)

    ad = CacheMindAdapter(fallback=Slow())
    ad.timeout_s = 0.05
    with pytest.raises(AdapterError) as ei:
        await ad.get("k")
    assert ei.value.category == "timeout"


def test_aegis_deny_closed_without_repo():
    from nexus.domain.models import ActionDescriptor, RiskClass, SecurityContext

    d = AegisAdapter().evaluate(
        ActionDescriptor(tool="t", risk_class=RiskClass.READ), SecurityContext(user_id="u", roles=["admin"])
    )
    assert d.decision.value == "DENY"
    assert d.reason_codes == ["aegis-repo-not-mounted"]
