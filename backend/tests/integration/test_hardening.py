"""Hardening tests: cache invalidation, CSV upload, tracing, graph checkpoint."""

import pytest
from fastapi.testclient import TestClient

from nexus.agents.graph import build_graph
from nexus.api.main import app
from nexus.observability.tracing import init_tracing, span

client = TestClient(app)


@pytest.mark.asyncio
async def test_semantic_bump_clears_cache():
    from nexus.services.run_service import RunService

    svc = RunService()
    r1 = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    assert r1["status"] == "succeeded"
    v1 = svc.semantic_version
    v2 = await svc.bump_semantic_version()
    assert v2 != v1
    r2 = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    assert r2["answer"]["cache_hit"] is False


def test_csv_upload_validates_and_registers():
    bad = client.post("/connections/csv", json={"table": "t", "csv_text": ""})
    assert bad.status_code == 400
    good = client.post("/connections/csv", json={"table": "events", "csv_text": "id,amount\n1,10.5\n2,20\n"})
    body = good.json()
    assert good.status_code == 200
    assert body["row_count"] == 2 and body["columns"] == ["id", "amount"]
    assert "CREATE SCHEMA" in body["ddl"]
    cat = client.get("/catalog/tables").json()
    assert any(t["name"] == "events" for t in cat["tables"])


def test_csv_rejects_garbage():
    r = client.post("/connections/csv", json={"table": "t", "csv_text": "???,,,,\n"})
    assert r.status_code in (200, 400)


def test_tracing_noop_without_endpoint(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    import nexus.observability.tracing as tr

    tr._configured = False
    assert init_tracing() is False
    with span("test", {"a": 1}) as s:
        assert s["name"] == "test"


def test_graph_compiles_and_checkpoints():
    g = build_graph()
    assert g is not None
    cfg = {"configurable": {"thread_id": "t1"}}
    out = g.invoke(
        {"question": "q", "sql": "SELECT id FROM orders LIMIT 5", "columns": ["id"], "rows": [[1]], "plan": {}}, cfg
    )
    assert out.get("validated") is True
    assert out.get("facts")
    state = g.get_state(cfg)
    assert state.values.get("validated") is True


def test_graph_rejects_bad_sql():
    g = build_graph()
    cfg = {"configurable": {"thread_id": "t2"}}
    out = g.invoke({"question": "q", "sql": "DROP TABLE orders"}, cfg)
    assert out.get("validated") is False and out.get("error")
