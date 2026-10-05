"""Deterministic risk classifier (spec §13.1). AST/tool-descriptor based, never LLM."""

from __future__ import annotations

import re
from typing import Any

from nexus.domain.models import ActionDescriptor, RiskClass, RiskLevel

_PII_HINT = re.compile(r"email|phone|name|ssn|address", re.IGNORECASE)


def classify_sql(sql: str, *, touches_pii: bool = False) -> tuple[RiskClass, RiskLevel]:
    low = sql.strip().lower()
    if re.search(r"\b(grant|revoke|create\s+(role|extension)|alter\s+role|drop\s+role)\b", low):
        return RiskClass.ADMIN, RiskLevel.CRITICAL
    if re.search(r"\b(delete|drop|truncate|alter)\b", low):
        return RiskClass.DESTRUCTIVE, RiskLevel.CRITICAL
    if re.search(r"\b(update|insert|create|merge)\b", low):
        return RiskClass.WRITE, RiskLevel.HIGH
    if touches_pii or _PII_HINT.search(low):
        return RiskClass.PII, RiskLevel.MEDIUM
    return RiskClass.READ, RiskLevel.LOW


def classify_tool(tool: str, args: dict[str, Any]) -> ActionDescriptor:
    if tool in ("postgres.query", "sql.execute"):
        sql = str(args.get("sql", ""))
        rc, rl = classify_sql(sql, touches_pii=bool(args.get("touches_pii")))
        return ActionDescriptor(tool=tool, risk_class=rc, risk_level=rl)
    if tool in ("export.csv", "export.api"):
        has_pii = bool(args.get("has_pii"))
        return ActionDescriptor(
            tool=tool,
            risk_class=RiskClass.EXPORT,
            risk_level=RiskLevel.HIGH if has_pii else RiskLevel.MEDIUM,
            has_pii=has_pii,
        )
    if tool in ("pipeline.deploy", "pipeline.promote"):
        return ActionDescriptor(tool=tool, risk_class=RiskClass.WRITE, risk_level=RiskLevel.HIGH)
    if tool in ("sandbox.exec", "dbt.build"):
        return ActionDescriptor(tool=tool, risk_class=RiskClass.EXEC, risk_level=RiskLevel.MEDIUM)
    return ActionDescriptor(tool=tool, risk_class=RiskClass.READ, risk_level=RiskLevel.LOW)
