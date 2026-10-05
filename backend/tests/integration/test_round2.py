"""Round-2 compliance: eval lookup, prompt goldens, clarify cap, idempotency, audit chain, budgets, invalidation."""

import pytest
from fastapi.testclient import TestClient

from nexus.api.main import app

client = TestClient(app)


def _analyst_headers() -> dict:
    tok = client.post("/auth/login", json={"email": "analyst@nexus.local", "password": "analyst"}).json()[
        "access_token"
    ]
    return {"Authorization": f"Bearer {tok}"}


def test_eval_run_lookup_by_config():
    h = _analyst_headers()
    created = client.post("/eval/runs", json={"limit": 1, "config": "lookup-probe"}, headers=h).json()
    assert created["n"] == 1
    got = client.get("/eval/runs/lookup-probe").json()
    assert got["config"] == "lookup-probe" and got["n"] == 1
    assert client.get("/eval/runs/does-not-exist").status_code == 404


def test_prompt_goldens_no_secrets():
    import pathlib

    prompts = sorted((pathlib.Path("src/nexus/agents/prompts")).glob("*.md"))
    assert {p.name for p in prompts} >= {"planner.md", "sql.md", "explainer.md"}
    banned = ("sk-ant-", "sk-", "BEGIN PRIVATE", "passwd", "api_key=")
    for p in prompts:
        text = p.read_text()
        assert len(text.strip()) > 50, p.name
        assert not any(b in text for b in banned), p.name
    assert "plan" in (prompts[0].parent / "planner.md").read_text().lower()
    assert "select" in (prompts[0].parent / "sql.md").read_text().lower()
    assert "fact" in (prompts[0].parent / "explainer.md").read_text().lower()


def test_clarify_rounds_capped_at_two():
    r = client.post("/ask", json={"question": "What was revenue last quarter?"}).json()
    run_id = r["run_id"]
    assert r["status"] == "awaiting_clarification"
    # empty answers keep the question vague -> still awaiting -> rounds accumulate
    assert client.post(f"/runs/{run_id}/clarify", json={"answers": {}}).status_code == 200
    second = client.get(f"/runs/{run_id}").json()
    if second["status"] == "awaiting_clarification":
        assert client.post(f"/runs/{run_id}/clarify", json={"answers": {}}).status_code == 200
        third = client.get(f"/runs/{run_id}").json()
        if third["status"] == "awaiting_clarification":
            over = client.post(f"/runs/{run_id}/clarify", json={"answers": {}})
            assert over.status_code == 409


def test_pipeline_idempotent_rerun():
    from nexus.dataeng.generator import generate_dbt, quality_report, write_pipeline_artifacts

    design_a = {"sources": ["orders"], "marts": ["m"]}
    f1 = generate_dbt("proj", design_a)
    p1 = write_pipeline_artifacts("pipelines", "pipe_idem", "v1", f1)
    h1 = __import__("hashlib").sha256(str(sorted(f1.items())).encode()).hexdigest()
    f2 = generate_dbt("proj", design_a)
    p2 = write_pipeline_artifacts("pipelines", "pipe_idem", "v1", f2)
    h2 = __import__("hashlib").sha256(str(sorted(f2.items())).encode()).hexdigest()
    assert p1 == p2 and h1 == h2  # re-run reproduces identical artifacts
    qr = quality_report({"parse": True})
    assert qr["passed"] is True


@pytest.mark.asyncio
async def test_audit_hash_chain_verifies():
    from nexus.services.run_service import RunService

    svc = RunService()
    await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    await svc.ask(question="DROP TABLE orders;", user={"sub": "t", "roles": ["analyst"]})
    assert len(svc.audit) >= 2
    prev = "GENESIS"
    for rec in svc.audit:
        assert rec["prev_hash"] == prev
        assert rec["hash"] and len(rec["hash"]) == 64
        prev = rec["hash"]


@pytest.mark.asyncio
async def test_per_user_budget_fails_safely():
    from nexus.services.run_service import RunService

    svc = RunService()
    svc.max_tokens_per_user = 5  # absurdly small: any LLM call breaches
    res = await svc.ask(
        question="What was revenue in September 2025?", user={"sub": "budget-user", "roles": ["analyst"]}
    )
    assert res["status"] == "failed_safely"
    assert "budget" in res["error"]


@pytest.mark.asyncio
async def test_catalog_edit_invalidates_plan_cache():
    from nexus.services.run_service import RunService

    svc = RunService()
    q = "What was revenue in September 2025?"
    first = await svc.ask(question=q, user={"sub": "t", "roles": ["analyst"]})
    assert first["status"] == "succeeded"
    second = await svc.ask(question=q, user={"sub": "t", "roles": ["analyst"]})
    assert second["answer"]["cache_hit"] is True
    n = await svc.cache.invalidate(connection_id="demo", tables=["orders"])
    assert n >= 1
    third = await svc.ask(question=q, user={"sub": "t", "roles": ["analyst"]})
    assert third["answer"]["cache_hit"] is False
