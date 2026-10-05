"""Pipeline approval flow: generate -> hash-bound approve -> deploy writes marker."""


def _admin(client):
    tok = client.post("/auth/login", json={"email": "admin@nexus.local", "password": "admin"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_pipeline_generate_approve_deploy():
    from fastapi.testclient import TestClient

    from nexus.api.main import app

    client = TestClient(app)
    h = _admin(client)
    gen = client.post("/pipelines/generate", json={"request": "daily health"}, headers=h).json()
    assert gen["approval_id"] and gen["artifact_hash"]
    assert client.get("/pipelines/pipe_demo").json()["status"] == "awaiting_approval"
    # deploy without approval is forbidden
    denied = client.post("/pipelines/pipe_demo/deploy", json={"approval_id": "nope"}, headers=h)
    assert denied.status_code == 403
    # approve (different user than anonymous requester is satisfied via admin login... requester
    # is the admin token sub here, so self-approval would fail; use analyst instead)
    tok2 = client.post("/auth/login", json={"email": "analyst@nexus.local", "password": "analyst"}).json()[
        "access_token"
    ]
    h2 = {"Authorization": f"Bearer {tok2}"}
    dec = client.post(
        f"/approvals/{gen['approval_id']}/decision", json={"approve": True, "comment": "lgtm"}, headers=h2
    ).json()
    assert dec["decision"] == "approved"
    dep = client.post("/pipelines/pipe_demo/deploy", json={"approval_id": gen["approval_id"]}, headers=h).json()
    assert dep["status"] == "deployed"
    assert client.get("/pipelines/pipe_demo").json()["status"] == "deployed"
    # idempotent re-deploy with the same approval reproduces the same state
    dep2 = client.post("/pipelines/pipe_demo/deploy", json={"approval_id": gen["approval_id"]}, headers=h).json()
    assert dep2["status"] == "deployed"
    assert "materialized" in dep2
