"""Heuristic chart spec (spec §8.1: heuristic default first). Pure, no IO."""

from __future__ import annotations

from typing import Any


def heuristic_chart(columns: list[str], plan: dict[str, Any]) -> dict[str, Any]:
    if len(columns) >= 2:
        return {"type": "bar", "x": columns[0], "y": columns[1], "title": "Result"}
    if len(columns) == 1:
        return {"type": "table", "x": columns[0], "y": columns[0], "title": "Result"}
    return {"type": "table", "x": "col", "y": "col", "title": "Empty"}
