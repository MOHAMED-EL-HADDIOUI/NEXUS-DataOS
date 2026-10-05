"""API hardening: idempotency keys, rate limits, clarify resume, approvals binding."""

from fastapi.testclient import TestClient

from nexus.api.main import app

client = TestClient(app)


def test_idempotency_key_replays_same_run():
    h = {"Idempotency-Key": "e2e-key-1"}
    r1 = client.post("/ask", json={"question": "What was revenue in September 2025?"}, headers=h)
    r2 = client.post("/ask", json={"question": "What was revenue in September 2025?"}, headers=h)
    assert r1.json()["run_id"] == r2.json()["run_id"]


def test_clarify_resume_flow():
    r = client.post("/ask", json={"question": "What was revenue last quarter?"})
    run_id = r.json()["run_id"]
    assert r.json()["status"] == "awaiting_clarification"
    d = client.post(f"/runs/{run_id}/clarify", json={"answers": {"time_range": "2025-09"}})
    assert d.status_code == 200
    assert d.json()["clarifications"] == {"time_range": "2025-09"}


def _admin_headers() -> dict:
    tok = client.post("/auth/login", json={"email": "admin@nexus.local", "password": "admin"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_approval_decision_binds_and_rejects_replay():
    r = client.post("/ask", json={"question": "Export all customer PII to CSV."})
    assert r.json()["status"] == "awaiting_approval"
    run_id = r.json()["run_id"]
    items = client.get("/approvals").json()["items"]
    assert any(a["run_id"] == run_id for a in items)
    h = _admin_headers()  # approver differs from anonymous requester
    d1 = client.post(f"/approvals/{run_id}/decision", json={"approve": True, "comment": "ok"}, headers=h)
    assert d1.json()["decision"] == "approved"
    d2 = client.post(f"/approvals/{run_id}/decision", json={"approve": True, "comment": "ok"}, headers=h)
    assert d2.status_code == 409


def test_audit_records_policy_version():
    client.post("/ask", json={"question": "What was revenue in September 2025?"})
    items = client.get("/audit").json()["items"]
    assert items and all("policy_version" in a for a in items)


def test_rate_limit_eventually_trips():
    from nexus.api.main import _buckets

    _buckets.clear()
    statuses = [client.post("/ask", json={"question": "hi"}).status_code for _ in range(65)]
    assert 429 in statuses
    _buckets.clear()
