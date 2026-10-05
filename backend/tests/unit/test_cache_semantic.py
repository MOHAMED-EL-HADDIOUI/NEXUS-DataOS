from nexus.adapters.cache.builtin import InMemorySqlCache
from nexus.evals.scorers import result_equivalent
from nexus.ports import CachedPlan, CacheKey
from nexus.semantic.layer import MetricCompiler, MetricDef, SemanticLayer


def test_cache_permission_isolation():
    import asyncio

    async def go():
        c = InMemorySqlCache()
        k1 = CacheKey(
            semantic_hash="h",
            connection_id="c",
            permission_fingerprint="analyst",
            semantic_version="1",
            schema_version="1",
        )
        k2 = CacheKey(
            semantic_hash="h",
            connection_id="c",
            permission_fingerprint="viewer",
            semantic_version="1",
            schema_version="1",
        )
        await c.put(k1, CachedPlan(sql="SELECT 1"), 60)
        assert await c.get(k2) is None
        assert (await c.get(k1)).sql == "SELECT 1"

    asyncio.run(go())


def test_result_equiv():
    assert result_equivalent([[1.0]], [[1.00001]], tolerance=0.01)
    assert not result_equivalent([[1]], [[2]])


def test_metric_compiler():
    layer = SemanticLayer(
        version=1,
        metrics={
            "revenue": MetricDef(
                name="revenue",
                type="simple",
                base_table="orders",
                expression="SUM(orders.total_amount)",
                filters=["orders.status = 'completed'"],
                certified=True,
            )
        },
    )
    mc = MetricCompiler(layer)
    sql = mc.compile("revenue")
    assert "SUM" in sql and "completed" in sql
    assert mc.validate_sql_uses_metric(
        "SELECT SUM(orders.total_amount) FROM orders WHERE orders.status = 'completed'", "revenue"
    )
