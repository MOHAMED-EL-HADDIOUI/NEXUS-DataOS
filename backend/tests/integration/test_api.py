from fastapi.testclient import TestClient

from nexus.api.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_ask_flow():
    r = client.post("/ask", json={"question": "What was revenue in September 2025?"})
    assert r.status_code == 200
    run_id = r.json()["run_id"]
    d = client.get(f"/runs/{run_id}").json()
    assert d["status"] == "succeeded"
    assert d["answer"]["narrative"]
    assert "2025-09-01" in d["answer"]["sql"]  # month grounded deterministically
    assert d["answer"]["facts"]


def test_lineage():
    r = client.post("/ask", json={"question": "What was revenue in September 2025?"})
    run_id = r.json()["run_id"]
    lin = client.get(f"/runs/{run_id}/lineage").json()
    assert "nodes" in lin and "edges" in lin
