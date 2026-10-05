"""dbt project content + sandbox client degradation (spec §15.1)."""

import pytest


def test_generated_project_declares_sources_and_tests():
    from nexus.dataeng.generator import generate_dbt

    files = generate_dbt("proj", {})
    assert "customers" in files["sources.yml"] and "nexus_demo" in files["sources.yml"]
    yml = files["schema.yml"]
    for test in ("not_null", "unique", "relationships", "accepted_values"):
        assert test in yml
    assert "stg_customers" in yml and "customer_health_daily" in yml


def test_generated_models_parse_as_postgres():
    from nexus.dataeng.generator import generate_dbt
    from nexus.sql_safety.validator import parse_sql

    files = generate_dbt("proj", {})
    for name, content in files.items():
        if name.endswith(".sql"):
            parse_sql(
                content.replace("{{ source('raw', 'customers') }}", "customers")
                .replace("{{ source('raw', 'orders') }}", "orders")
                .replace("{{ ref('stg_orders') }}", "stg_orders")
            )


@pytest.mark.asyncio
async def test_sandbox_dbt_unreachable_degrades(monkeypatch):
    from nexus.dataeng import sandbox_client

    monkeypatch.delenv("SANDBOX_URL", raising=False)
    res = await sandbox_client.run_sandbox_dbt({"a.sql": "select 1"})
    assert res["ok"] is False and res["reached"] is False
    monkeypatch.setenv("SANDBOX_URL", "http://127.0.0.1:1")
    res2 = await sandbox_client.run_sandbox_dbt({"a.sql": "select 1"})
    assert res2["ok"] is False and res2["reached"] is False


def test_pipeline_generate_reports_sandbox_outcome():
    from fastapi.testclient import TestClient

    from nexus.api.main import app

    client = TestClient(app)
    tok = client.post("/auth/login", json={"email": "engineer@nexus.local", "password": "engineer"}).json()[
        "access_token"
    ]
    gen = client.post(
        "/pipelines/generate", json={"request": "daily health"}, headers={"Authorization": f"Bearer {tok}"}
    ).json()
    assert "sandbox" in gen and "quality_report" in gen
    assert gen["quality_report"]["tests"]["parse"] is True
