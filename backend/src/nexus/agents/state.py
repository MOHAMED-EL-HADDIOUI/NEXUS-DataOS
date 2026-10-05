"""LangGraph state (spec §8.2)."""

from __future__ import annotations

from typing import Any, TypedDict


class RunState(TypedDict, total=False):
    question: str
    connection_id: str
    workspace_id: str
    user_id: str
    roles: list[str]
    plan: dict[str, Any]
    schema_ctx: dict[str, Any]
    sql: str
    validated: bool
    attempts: int
    rows: list[list[Any]]
    columns: list[str]
    facts: list[dict[str, Any]]
    chart: dict[str, Any]
    narrative: str
    used_facts: list[str]
    reliability: str
    reliability_reasons: list[str]
    warnings: list[str]
    status: str
    error: str
