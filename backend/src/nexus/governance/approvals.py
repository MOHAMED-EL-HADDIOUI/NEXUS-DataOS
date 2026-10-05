"""Approvals: hash-bound, approver != requester, expiry, single-use (spec §13.6)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from nexus.core.errors import NexusError


class ApprovalError(NexusError):
    code = "APPROVAL_INVALID"


class ApprovalRequest:
    def __init__(self, run_id: str, requester: str, action: str, risk: str, artifact: str, ttl_s: int = 3600) -> None:
        self.id = hashlib.sha256(f"{run_id}:{action}:{artifact}".encode()).hexdigest()[:12]
        self.run_id = run_id
        self.requester = requester
        self.action = action
        self.risk = risk
        self.artifact_hash = hashlib.sha256(artifact.encode()).hexdigest()
        self.artifact_preview = artifact[:500]
        self.expires_at = datetime.now(UTC) + timedelta(seconds=ttl_s)
        self.decided = False
        self.decision: str | None = None

    def decide(self, approver: str, approve: bool, artifact: str, *, allow_self: bool = False) -> str:
        if self.decided:
            raise ApprovalError("approval replay rejected")
        if datetime.now(UTC) > self.expires_at:
            raise ApprovalError("approval expired")
        if not allow_self and approver == self.requester:
            raise ApprovalError("approver must differ from requester")
        h = hashlib.sha256(artifact.encode()).hexdigest()
        if h != self.artifact_hash:
            raise ApprovalError("artifact changed; new approval required")
        self.decided = True
        self.decision = "approved" if approve else "rejected"
        return self.decision
