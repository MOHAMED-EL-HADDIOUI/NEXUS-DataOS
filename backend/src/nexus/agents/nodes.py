"""Graph nodes: deterministic where possible; LLM only via ModelGateway (spec §8.1)."""

from __future__ import annotations

from typing import Any

from nexus.agents.state import RunState
from nexus.core.errors import ClaimVerificationFailed
from nexus.domain.claims import verify_narrative
from nexus.domain.viz import heuristic_chart

__all__ = ["build_answer", "explain_with_verifier", "heuristic_chart", "needs_clarification"]


def needs_clarification(plan: dict[str, Any], retrieval_score: float = 1.0) -> list[dict[str, str]]:
    amb = list(plan.get("ambiguities", []))
    if retrieval_score < 0.3:
        amb.append({"kind": "retrieval", "question": "Which table did you mean?", "options": []})
    if not plan.get("time_range") and plan.get("intent") in (
        "aggregation",
        "comparison",
        "root_cause",
    ):
        amb.append(
            {
                "kind": "time_range",
                "question": "Which time range?",
                "options": ["last 30 days", "2025-09", "2025-Q3"],
            }
        )
    return amb


async def explain_with_verifier(narrative_tpl: str, used: list[str], facts: list[dict[str, Any]]) -> str:
    for _ in range(3):
        try:
            return verify_narrative(narrative_tpl, facts)
        except ClaimVerificationFailed:
            narrative_tpl = "See table. Value: {{fact:f1}}." if any(f["id"] == "f1" for f in facts) else "See table."
    return "See table below."


def build_answer(state: RunState) -> dict[str, Any]:
    return {
        "narrative": state.get("narrative", ""),
        "columns": state.get("columns", []),
        "rows": state.get("rows", []),
        "chart": state.get("chart", {}),
        "reliability": state.get("reliability", "medium"),
        "reliability_reasons": state.get("reliability_reasons", []),
        "warnings": state.get("warnings", []),
    }
