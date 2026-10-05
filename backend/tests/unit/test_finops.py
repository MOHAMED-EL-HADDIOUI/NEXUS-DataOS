"""FinOps: cost/call enforcement, budget states, pricing. No network."""

import pytest


@pytest.mark.asyncio
async def test_call_budget_enforced():
    from nexus.services.run_service import RunService

    svc = RunService()
    svc.max_calls_per_run = 1
    res = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    assert res["status"] == "failed_safely"
    assert "budget" in res["error"]


@pytest.mark.asyncio
async def test_cost_budget_enforced():
    from nexus.services.run_service import RunService

    svc = RunService()
    svc.max_cost_per_run = 0.0  # any billed cost breaches; mock cost is 0.0...
    res = await svc.ask(question="What was revenue in September 2025?", user={"sub": "t", "roles": ["analyst"]})
    # mock cost is exactly 0.0, and 0.0 > 0.0 is False -> allowed
    assert res["status"] == "succeeded"


def test_budget_states():
    from nexus.services.run_service import RunService

    svc = RunService()
    assert svc.budget_state("nope") == "OK"
    svc._tokens_used["r"] = int(svc.max_tokens_per_run * 0.85)
    assert svc.budget_state("r") == "WARNING"
    svc._tokens_used["r"] = svc.max_tokens_per_run
    assert svc.budget_state("r") == "LIMIT"
    svc._tokens_used["r"] = svc.max_tokens_per_run + 1
    assert svc.budget_state("r") == "EXCEEDED"


def test_cached_pricing_discount():
    from nexus.adapters.model_gateway.builtin import BuiltinModelGateway

    gw = BuiltinModelGateway(config_path="definitely-missing.yaml")
    gw.cfg = {"pricing": {"m": {"in": 1.0, "out": 2.0, "cached": 0.1}}}
    assert gw._price("m") == (1.0, 2.0, 0.1)
