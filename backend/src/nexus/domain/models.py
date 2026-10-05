"""Pure domain models — no IO, no imports from adapters/services/agents/api."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid4().hex[:12]}" if prefix else uuid4().hex[:12]


class RunStatus(str, Enum):
    RUNNING = "running"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    AWAITING_APPROVAL = "awaiting_approval"
    SUCCEEDED = "succeeded"
    FAILED_SAFELY = "failed_safely"
    DENIED = "denied"
    CANCELLED = "cancelled"


class RiskClass(str, Enum):
    READ = "READ"
    PII = "PII"
    EXPORT = "EXPORT"
    WRITE = "WRITE"
    DESTRUCTIVE = "DESTRUCTIVE"
    ADMIN = "ADMIN"
    EXEC = "EXEC"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class PolicyDecisionType(str, Enum):
    ALLOW = "ALLOW"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    DENY = "DENY"


class Ambiguity(BaseModel):
    kind: str
    question: str
    options: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    intent: Literal[
        "lookup",
        "aggregation",
        "comparison",
        "root_cause",
        "pipeline_request",
        "action_request",
        "out_of_scope",
    ]
    metrics: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    time_range: dict[str, Any] | None = None
    candidate_tables: list[str] = Field(default_factory=list)
    operations: list[str] = Field(default_factory=list)
    ambiguities: list[Ambiguity] = Field(default_factory=list)
    risk_hint: str = "read"


class FactRef(BaseModel):
    query_id: str
    row: int
    column: str


class Fact(BaseModel):
    id: str
    kind: str = "computed"
    ref: FactRef
    format: str = "raw"
    value: Any


class ActionDescriptor(BaseModel):
    tool: str
    risk_class: RiskClass
    risk_level: RiskLevel = RiskLevel.LOW
    has_pii: bool = False
    requires_role: str | None = None
    artifact_hash: str | None = None
    connection_id: str | None = None
    tables: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)


class PolicyDecision(BaseModel):
    decision: PolicyDecisionType
    reason_codes: list[str] = Field(default_factory=list)
    policy_version: str = "1"


class SecurityContext(BaseModel):
    user_id: str
    roles: list[str] = Field(default_factory=list)
    workspace_id: str = "default"
    run_id: str = ""
    permissions: list[str] = Field(default_factory=list)


class ChartSpec(BaseModel):
    type: Literal["line", "bar", "pie", "table", "scatter"]
    x: str
    y: str
    group_by: str | None = None
    title: str | None = None
