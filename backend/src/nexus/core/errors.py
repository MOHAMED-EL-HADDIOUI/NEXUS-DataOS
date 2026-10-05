"""Stable error taxonomy with error codes (spec §25)."""

from __future__ import annotations


class NexusError(Exception):
    code: str = "NEXUS_INTERNAL"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code


class SqlRejected(NexusError):
    code = "SQL_REJECTED"


class PolicyDenied(NexusError):
    code = "POLICY_DENIED"


class ApprovalRequired(NexusError):
    code = "APPROVAL_REQUIRED"


class ValidationFailed(NexusError):
    code = "VALIDATION_FAILED"


class ClaimVerificationFailed(NexusError):
    code = "CLAIM_VERIFICATION_FAILED"


class BudgetExceeded(NexusError):
    code = "BUDGET_EXCEEDED"


class SandboxFailed(NexusError):
    code = "SANDBOX_FAILED"
