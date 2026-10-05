import pytest

from nexus.domain.models import ActionDescriptor, RiskClass, SecurityContext
from nexus.governance.approvals import ApprovalError, ApprovalRequest
from nexus.governance.pii import mask_rows
from nexus.governance.policy import PolicyEngine
from nexus.governance.risk import classify_sql


def test_classify_read():
    rc, rl = classify_sql("SELECT id FROM orders")
    assert rc == RiskClass.READ


def test_classify_destructive():
    rc, _ = classify_sql("DELETE FROM customers")
    assert rc == RiskClass.DESTRUCTIVE


def test_policy_allow_read(tmp_path):
    p = tmp_path / "pol.yaml"
    p.write_text(
        "version: 1\nrules:\n  - id: r\n    match: {risk_class: READ}\n    decision: ALLOW\n    reason_codes: [ok]\n"
    )
    e = PolicyEngine(str(p))
    d = e.evaluate(
        ActionDescriptor(tool="t", risk_class=RiskClass.READ),
        SecurityContext(user_id="u", roles=["analyst"]),
    )
    assert d.decision.value == "ALLOW"


def test_approval_binding():
    a = ApprovalRequest("r1", "alice", "deploy", "HIGH", "artifact-v1")
    assert a.decide("bob", True, "artifact-v1") == "approved"
    with pytest.raises(ApprovalError):
        a.decide("bob", True, "artifact-v1")


def test_approval_swap_rejected():
    a = ApprovalRequest("r1", "alice", "deploy", "HIGH", "artifact-v1")
    with pytest.raises(ApprovalError):
        a.decide("bob", True, "artifact-v2")


def test_self_approval_rejected():
    a = ApprovalRequest("r1", "alice", "deploy", "HIGH", "artifact-v1")
    with pytest.raises(ApprovalError):
        a.decide("alice", True, "artifact-v1")


def test_pii_masking():
    rows = [{"email": "a@x.com", "id": 1}]
    out = mask_rows(rows, {"email": "pii:email", "id": None}, exposure="masked_rows", user_roles=["viewer"])
    assert out[0]["email"] != "a@x.com"
    out2 = mask_rows(rows, {"email": "pii:email"}, exposure="masked_rows", user_roles=["pii_reader"])
    assert out2[0]["email"] == "a@x.com"
