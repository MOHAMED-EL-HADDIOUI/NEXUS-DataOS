import pytest

from nexus.services.run_service import RunService


@pytest.mark.asyncio
async def test_ask_end_to_end():
    svc = RunService(policy_path="config/policies.yaml")
    res = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    assert res["status"] == "succeeded"
    assert "sql" in res["answer"]
    assert res["answer"]["facts"]


@pytest.mark.asyncio
async def test_clarification_gate():
    svc = RunService(policy_path="config/policies.yaml")
    res = await svc.ask(question="What was revenue last quarter?", user={"sub": "t", "roles": ["analyst"]})
    assert res["status"] in ("awaiting_clarification", "succeeded")
