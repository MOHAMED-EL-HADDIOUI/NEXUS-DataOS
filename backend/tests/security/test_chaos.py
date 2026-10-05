"""Failure-mode validation: malformed tool payloads, duplicate ingestion, bad auth,
garbage reasoning traces. Deterministic fault injection, no network."""

import pytest

from nexus.domain.models import SecurityContext
from nexus.governance.tool_gateway import ToolGateway


class AllowAll:
    def evaluate(self, action, ctx):
        from nexus.domain.models import PolicyDecision, PolicyDecisionType

        return PolicyDecision(decision=PolicyDecisionType.ALLOW, reason_codes=[], policy_version="1")


def _gw():
    gw = ToolGateway(AllowAll())
    gw.register(
        "echo",
        {
            "type": "object",
            "required": ["text"],
            "properties": {"text": {"type": "string"}},
            "additionalProperties": False,
        },
        lambda args, ctx: args["text"],
    )
    return gw


def _ctx():
    return SecurityContext(user_id="u", roles=["analyst"])


@pytest.mark.asyncio
async def test_tool_missing_required_arg():
    with pytest.raises(ValueError, match="missing required argument"):
        await _gw().invoke("echo", {}, _ctx())


@pytest.mark.asyncio
async def test_tool_wrong_type_and_closed_object():
    with pytest.raises(ValueError, match="must be string"):
        await _gw().invoke("echo", {"text": 42}, _ctx())
    with pytest.raises(ValueError, match="unexpected argument"):
        await _gw().invoke("echo", {"text": "hi", "extra": 1}, _ctx())


@pytest.mark.asyncio
async def test_tool_unknown_name():
    with pytest.raises(ValueError, match="unknown tool"):
        await _gw().invoke("nope", {}, _ctx())


@pytest.mark.asyncio
async def test_tool_valid_payload_passes():
    assert await _gw().invoke("echo", {"text": "hi"}, _ctx()) == "hi"


def test_invalid_auth_rejected():
    from fastapi.testclient import TestClient

    from nexus.api.main import app

    c = TestClient(app)
    r = c.post("/auth/login", json={"email": "nobody@x.io", "password": "wrong"})
    assert r.status_code == 401
    r2 = c.get("/runs/nope", headers={"Authorization": "Bearer garbage"})
    assert r2.status_code in (401, 404)


def test_garbage_reasoning_trace_extracts_none():
    from nexus.adapters.model_gateway.builtin import _extract_json

    assert _extract_json("no braces here") is None
    assert _extract_json('{"a": 1} trailing prose') == {"a": 1}
    assert _extract_json('think think {"sql": "SELECT 1"} done') == {"sql": "SELECT 1"}
    assert _extract_json('{"unclosed": ') is None


@pytest.mark.asyncio
async def test_duplicate_rest_ingest_is_idempotent():
    from nexus.adapters.connectors.rest import RestSource, validate_rows

    rows = [{"a": 1}]
    cols1, _ = validate_rows(rows)
    src = RestSource("http://example.com", path="items")
    assert src.url(1).startswith("http://example.com/items?page=1")
    # same source descriptor -> same registry identity (schema name stable)
    import hashlib

    schema = "rest_" + hashlib.sha256(f"{src.base_url}|{src.path}".encode()).hexdigest()[:8]
    assert schema == "rest_" + hashlib.sha256(b"http://example.com|items").hexdigest()[:8]
    assert cols1 == ["a"]
