"""Append-only audit (spec §13.7). App role INSERT-only; optional hash chain."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class AuditRecord:
    workspace_id: str
    actor: str
    run_id: str
    tool: str
    action_class: str
    risk: str
    decision: str
    reason_codes: list[str] = field(default_factory=list)
    policy_version: str = "1"
    artifact_hash: str | None = None
    trace_id: str = ""
    ts: datetime = field(default_factory=lambda: datetime.now(UTC))
    prev_hash: str = "GENESIS"
    hash: str = ""

    def seal(self) -> AuditRecord:
        payload = (
            f"{self.ts.isoformat()}|{self.workspace_id}|{self.actor}"
            f"|{self.run_id}|{self.tool}|{self.decision}|{self.prev_hash}"
        )
        self.hash = hashlib.sha256(payload.encode()).hexdigest()
        return self
