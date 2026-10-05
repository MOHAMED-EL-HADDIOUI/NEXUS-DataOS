"""Cost gate via EXPLAIN (FORMAT JSON). Rejects above configured cost/rows."""

from __future__ import annotations

from typing import Any

from nexus.core.errors import SqlRejected


def check_explain(plan: list[dict[str, Any]], *, max_cost: float, max_rows: float) -> float:
    try:
        total_cost = float(plan[0]["Plan"]["Total Cost"])
        est_rows = float(plan[0]["Plan"].get("Plan Rows", 0))
    except Exception:
        return 0.0
    if total_cost > max_cost:
        raise SqlRejected(f"cost gate: estimated cost {total_cost} > {max_cost}")
    if est_rows > max_rows:
        raise SqlRejected(f"cost gate: estimated rows {est_rows} > {max_rows}")
    return total_cost
