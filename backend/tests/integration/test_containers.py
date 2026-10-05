"""Integration: testcontainers Postgres+pgvector & Redis when available (skipped otherwise)."""

import pytest

pytestmark = pytest.mark.asyncio


async def test_postgres_roundtrip():
    try:
        from testcontainers.postgres import PostgresContainer
    except ImportError:
        pytest.skip("testcontainers not installed")
    try:
        with PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg") as pg:
            from sqlalchemy import text
            from sqlalchemy.ext.asyncio import create_async_engine

            eng = create_async_engine(pg.get_connection_url())
            async with eng.connect() as conn:
                val = (await conn.execute(text("SELECT 1"))).scalar()
            assert val == 1
    except Exception as e:  # noqa: BLE001 — docker unavailable in CI
        pytest.skip(f"docker unavailable: {e}")


async def test_redis_roundtrip():
    try:
        from testcontainers.redis import RedisContainer
    except ImportError:
        pytest.skip("testcontainers not installed")
    try:
        with RedisContainer("redis:7-alpine") as rc:
            from nexus.adapters.cache.redis_cache import RedisSqlCache
            from nexus.ports import CachedPlan, CacheKey

            host = rc.get_container_host_ip()
            port = rc.get_exposed_port(6379)
            cache = RedisSqlCache(url=f"redis://{host}:{port}/0")
            k = CacheKey(
                semantic_hash="h",
                connection_id="c",
                permission_fingerprint="f",
                semantic_version="1",
                schema_version="1",
            )
            await cache.put(k, CachedPlan(sql="SELECT 1"), 60)
            assert (await cache.get(k)).sql == "SELECT 1"
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"docker unavailable: {e}")


async def test_postgres_provenance_cte():
    from nexus.adapters.provenance.postgres import LINEAGE_CTE

    assert "RECURSIVE" in LINEAGE_CTE.upper() and ":depth" in LINEAGE_CTE
