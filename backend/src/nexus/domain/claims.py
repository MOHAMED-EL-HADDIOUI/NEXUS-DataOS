"""Claim verification (spec §11.2). Deterministic, must pass before display.

Pure computation, no IO — lives in domain so services can use it without
inverting the layering in §6.1.
"""

from __future__ import annotations

import re
from typing import Any

from nexus.core.errors import ClaimVerificationFailed

FACT_RE = re.compile(r"\{\{fact:([A-Za-z0-9_\-]+)\}\}")
NUM_RE = re.compile(r"(?<![\w{:.])(-?\d[\d,]*\.?\d*\s?%?)")
ALLOWED_NUM_WORDS = {"2025", "2026", "2024"}


def verify_narrative(narrative: str, facts: list[dict[str, Any]], *, tolerance: float = 1e-6) -> str:
    by_id = {f["id"]: f for f in facts}
    used = FACT_RE.findall(narrative)
    if not used:
        # table-only fallback allowed upstream; here require at least no bare numbers
        pass
    for fid in used:
        if fid not in by_id:
            raise ClaimVerificationFailed(f"unknown fact {fid}")
    # strip fact placeholders, then reject bare numeric literals except allowlisted years/dates
    stripped = FACT_RE.sub("", narrative)
    # remove dates like 2025-09-01 and years
    stripped2 = re.sub(r"\b(19|20)\d{2}(-\d{2}(-\d{2})?)?\b", "", stripped)
    for m in NUM_RE.finditer(stripped2):
        tok = m.group(1).strip()
        if not tok:
            continue
        # allow ordinals/count words handled upstream; here reject any remaining numbers
        raise ClaimVerificationFailed(f"bare numeric literal not backed by fact: {tok!r}")

    # render facts
    def fmt(f: dict[str, Any]) -> str:
        v = f.get("value")
        num = v if isinstance(v, (int, float)) else None
        fmt_s = str(f.get("format", "raw"))
        if fmt_s.startswith("percent"):
            try:
                dec = int(fmt_s.split(":")[1]) if ":" in fmt_s else 1
                base = num if num is not None else float(str(v))
                return f"{base * 100:.{dec}f}%"
            except Exception:
                return str(v)
        if fmt_s.startswith("currency"):
            try:
                base = num if num is not None else float(str(v))
                return f"${base:,.2f}"
            except Exception:
                return str(v)
        return str(v)

    rendered = narrative
    for fid in used:
        rendered = rendered.replace("{{fact:" + fid + "}}", fmt(by_id[fid]))
    return rendered


def compute_facts(columns: list[str], rows: list[list[Any]]) -> list[dict[str, Any]]:
    """Deterministic analytics facts (spec §8.1): expose first scalar + row count."""
    facts: list[dict[str, Any]] = []
    facts.append(
        {
            "id": "f_rowcount",
            "kind": "computed",
            "ref": {"query_id": "q", "row": -1, "column": "__count__"},
            "format": "raw",
            "value": len(rows),
        }
    )
    if rows and columns:
        v = rows[0][0]
        facts.append(
            {
                "id": "f1",
                "kind": "computed",
                "ref": {"query_id": "q", "row": 0, "column": columns[0]},
                "format": "raw",
                "value": v,
            }
        )
        if len(columns) > 1 and len(rows[0]) > 1:
            facts.append(
                {
                    "id": "f2",
                    "kind": "computed",
                    "ref": {"query_id": "q", "row": 0, "column": columns[1]},
                    "format": "raw",
                    "value": rows[0][1],
                }
            )
    return facts
