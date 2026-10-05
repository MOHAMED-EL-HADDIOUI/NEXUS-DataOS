"""Execution-accuracy scorer: order-insensitive result-set equivalence with tolerance (spec §16.2)."""

from __future__ import annotations

from typing import Any


def result_equivalent(a: list[list[Any]], b: list[list[Any]], *, tolerance: float = 1e-3) -> bool:
    if len(a) != len(b):
        return False

    def norm(rows: list[list[Any]]) -> list[tuple]:
        out = []
        for r in rows:
            out.append(tuple(_norm_cell(c, tolerance) for c in r))
        return sorted(out)

    return norm(a) == norm(b)


def _norm_cell(c: Any, tol: float) -> Any:
    if isinstance(c, float):
        return round(c / tol) if tol else c
    return c
