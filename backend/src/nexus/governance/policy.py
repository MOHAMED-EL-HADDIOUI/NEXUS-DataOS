"""YAML policy engine (spec §13.3). Pure Python, no LLM."""

from __future__ import annotations

from typing import Any

import yaml

from nexus.domain.models import (
    ActionDescriptor,
    PolicyDecision,
    PolicyDecisionType,
    SecurityContext,
)


class PolicyEngine:
    def __init__(self, path: str, version: str = "1") -> None:
        with open(path) as f:
            self.rules: list[dict[str, Any]] = (yaml.safe_load(f) or {}).get("rules", [])
        self.version = version

    def evaluate(self, action: ActionDescriptor, ctx: SecurityContext) -> PolicyDecision:
        # approver != requester and replay handled in approvals service; here rule match
        for rule in self.rules:
            match = rule.get("match", {})
            if self._matches(match, action, ctx):
                return PolicyDecision(
                    decision=PolicyDecisionType(rule["decision"]),
                    reason_codes=list(rule.get("reason_codes", [])),
                    policy_version=self.version,
                )
        # default: pii raw without role -> deny
        if action.risk_class.value == "PII" and "pii_reader" not in ctx.roles:
            return PolicyDecision(
                decision=PolicyDecisionType.DENY,
                reason_codes=["pii-reader-required"],
                policy_version=self.version,
            )
        if action.risk_class.value in ("DESTRUCTIVE", "ADMIN"):
            return PolicyDecision(
                decision=PolicyDecisionType.DENY,
                reason_codes=["default-deny"],
                policy_version=self.version,
            )
        return PolicyDecision(
            decision=PolicyDecisionType.ALLOW,
            reason_codes=["default-allow"],
            policy_version=self.version,
        )

    def _matches(self, match: dict[str, Any], action: ActionDescriptor, ctx: SecurityContext) -> bool:
        for k, v in match.items():
            if k == "risk_class" and action.risk_class.value != v:
                return False
            if k == "risk_level" and action.risk_level.value != v:
                return False
            if k == "has_pii" and action.has_pii != v:
                return False
            # requires_role on a DENY rule: rule applies only when role is missing
            if k == "requires_role":
                if v in ctx.roles:
                    return False  # has role -> deny rule does not apply
                continue
        # special: pii-raw-needs-role matches only when missing role
        if match.get("risk_class") == "PII" and "pii_reader" in ctx.roles:
            return False
        return True
