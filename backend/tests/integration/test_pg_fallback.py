"""Postgres primary with SQLite fallback (spec: separate demo source DB)."""

import pytest


@pytest.mark.asyncio
async def test_postgres_unreachable_falls_back_to_sqlite(monkeypatch):
    from nexus.services.run_service import RunService

    monkeypatch.setenv("NEXUS_DEMO_DSN", "postgresql://127.0.0.1:1/nope")
    svc = RunService()
    res = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    assert res["status"] == "succeeded"
    nodes = [s["node"] for s in svc.traces[res["run_id"]]]
    assert "execute_fallback" in nodes
    assert any(s.get("engine") == "sqlite-demo" for s in svc.traces[res["run_id"]] if s["node"] == "execute")
    assert svc._pg_demo_ok is False


@pytest.mark.asyncio
async def test_no_dsn_uses_sqlite_directly(monkeypatch):
    from nexus.services.run_service import RunService

    monkeypatch.delenv("NEXUS_DEMO_DSN", raising=False)
    svc = RunService()
    res = await svc.ask(question="How many completed orders are there?", user={"sub": "t", "roles": ["analyst"]})
    assert res["status"] == "succeeded"
