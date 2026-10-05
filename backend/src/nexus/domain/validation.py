"""Deterministic result validation (spec §8.6). Pure computation, no IO.

Lives in domain (not agents/) so services can use it without inverting the
layering in §6.1: agents orchestrate, domain computes.
"""

from __future__ import annotations

from typing import Any


def validate_result(
    columns: list[str],
    rows: list[list[Any]],
    *,
    constraints: dict[str, Any] | None = None,
    null_threshold: float = 0.5,
    pop_threshold: float = 0.5,
    prev_value: float | None = None,
) -> tuple[list[str], bool]:
    warnings: list[str] = []
    suspicious = False
    if not rows:
        warnings.append("empty result")
        return warnings, False
    n = len(rows)
    for j, c in enumerate(columns):
        nulls = sum(1 for r in rows if r[j] is None)
        if n and nulls / n > null_threshold:
            warnings.append(f"high null rate in {c}: {nulls}/{n}")
            suspicious = True
    if constraints and "min" in constraints:
        try:
            for r in rows:
                for v in r:
                    if isinstance(v, (int, float)) and v < float(constraints["min"]):
                        warnings.append("constraint violated: value below min")
                        suspicious = True
                        break
        except Exception:
            pass
    if prev_value is not None and rows and isinstance(rows[0][0], (int, float)) and prev_value:
        change = abs(float(rows[0][0]) - prev_value) / abs(prev_value)
        if change > pop_threshold:
            warnings.append(f"period-over-period change {change:.1%} exceeds threshold")
            suspicious = True
    return warnings, suspicious


def reliability_score(
    *, repair_attempts: int, warnings: list[str], uncertified: bool, assumptions: int, tiny: bool
) -> tuple[str, list[str]]:
    reasons: list[str] = []
    score = 2  # 2 high, 1 medium, 0 low
    if repair_attempts > 0:
        reasons.append(f"repair_attempts={repair_attempts}")
        score -= 1
    if warnings:
        reasons.append(f"warnings={len(warnings)}")
        score -= 1
    if uncertified:
        reasons.append("uncertified metric")
        score -= 1
    if assumptions:
        reasons.append(f"assumptions={assumptions}")
    if tiny:
        reasons.append("tiny result set")
        score -= 1
    label = "high" if score >= 2 else ("medium" if score == 1 else "low")
    return label, reasons
