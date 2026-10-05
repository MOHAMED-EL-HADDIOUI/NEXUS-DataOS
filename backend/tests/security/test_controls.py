"""Security controls: CORS allowlist, Redis/memory rate limits, request IDs. No network."""

import pytest
from fastapi.testclient import TestClient

from nexus.api import main as api_main
from nexus.api.main import app

client = TestClient(app)


def test_cors_not_wildcard():
    cors = [m for m in app.user_middleware if "cors" in str(getattr(m, "cls", "")).lower()]
    assert cors, "CORS middleware must be registered"
    origins = cors[0].kwargs.get("allow_origins", ["*"])
    assert "*" not in origins
    assert any("localhost" in o for o in origins)


def test_request_id_echo_and_mint():
    r1 = client.get("/health", headers={"X-Request-ID": "probe-123"})
    assert r1.headers["X-Request-ID"] == "probe-123"
    r2 = client.get("/health")
    assert len(r2.headers["X-Request-ID"]) >= 8


def test_oversized_question_rejected():
    r = client.post("/ask", json={"question": "x" * 4001})
    assert r.status_code == 422
    r2 = client.post("/ask", json={"question": "What was revenue in September 2025?"})
    assert r2.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_memory_blocks_and_recovers():
    api_main._buckets.clear()
    api_main._redis_ok = False  # force memory path
    user = {"sub": "rl-user", "roles": ["viewer"]}
    for _ in range(60):
        await api_main.rate_limit_async(user)
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        await api_main.rate_limit_async(user)
    api_main._buckets.clear()
    await api_main.rate_limit_async(user)  # recovered
    api_main._redis_ok = None


@pytest.mark.asyncio
async def test_rate_limit_redis_unreachable_falls_back(monkeypatch):
    import os

    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")
    api_main._redis_client = None
    api_main._redis_ok = None
    api_main._buckets.clear()
    await api_main.rate_limit_async({"sub": "rl2", "roles": ["viewer"]})
    assert api_main._redis_ok is False
    del os.environ["REDIS_URL"]
    api_main._redis_client = None
    api_main._redis_ok = None
