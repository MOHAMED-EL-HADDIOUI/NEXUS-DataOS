"""MCP server exposing NEXUS tools (spec Phase 5). Config-only switch of adapters."""

from __future__ import annotations

TOOLS = [
    "query_database",
    "inspect_schema",
    "search_catalog",
    "calculate_metric",
    "generate_chart",
    "get_lineage",
    "create_pipeline",
    "request_approval",
]


def describe() -> list[str]:
    return TOOLS
