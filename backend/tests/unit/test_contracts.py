"""Contract tests every port adapter must pass (spec §24)."""

import pytest

from nexus.adapters.cache.builtin import InMemorySqlCache
from nexus.adapters.provenance.builtin import InMemoryProvenance
from nexus.ports import CachedPlan, CacheKey, ProvEdge, ProvNode


@pytest.mark.asyncio
async def test_cache_contract():
    c = InMemorySqlCache()
    k = CacheKey(
        semantic_hash="h",
        connection_id="c1",
        permission_fingerprint="f",
        semantic_version="1",
        schema_version="1",
    )
    assert await c.get(k) is None
    await c.put(k, CachedPlan(sql="SELECT 1"), 60)
    assert (await c.get(k)).sql == "SELECT 1"
    assert await c.invalidate(connection_id="c1", tables=[]) >= 1


@pytest.mark.asyncio
async def test_provenance_contract():
    p = InMemoryProvenance()
    await p.record(
        [ProvNode(id="a", type="table", ref="orders"), ProvNode(id="b", type="query", ref="q")],
        [ProvEdge(src="a", dst="b", relation="queried_by")],
    )
    lin = await p.lineage("b")
    assert len(lin["nodes"]) == 2
