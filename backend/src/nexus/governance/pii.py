"""PII tagging / masking + llm_data_exposure (spec §13.4)."""

from __future__ import annotations

from typing import Any

MASK = "***"

PII_TAGS = {"pii:email", "pii:phone", "pii:name", "pii:ssn", "pii:address"}


def mask_value(tag: str | None, value: Any) -> Any:
    if not tag:
        return value
    if value is None:
        return None
    s = str(value)
    if "email" in tag:
        parts = s.split("@")
        if len(parts) == 2:
            return f"{parts[0][:1]}***@{parts[1]}"
        return MASK
    if "phone" in tag:
        return f"***-{s[-4:]}" if len(s) >= 4 else MASK
    if "name" in tag:
        return f"{s[:1]}***"
    return MASK


def mask_rows(
    rows: list[dict[str, Any]],
    col_tags: dict[str, str | None],
    *,
    exposure: str,
    user_roles: list[str],
) -> list[dict[str, Any]]:
    """exposure: none | aggregates | masked_rows. Raw PII needs pii_reader role."""
    if exposure == "none":
        return []
    out: list[dict[str, Any]] = []
    for r in rows:
        nr: dict[str, Any] = {}
        for k, v in r.items():
            tag = col_tags.get(k)
            if tag and "pii_reader" not in user_roles:
                nr[k] = mask_value(tag, v) if exposure == "masked_rows" else MASK
            else:
                nr[k] = v
        out.append(nr)
    return out


def small_cell_suppress(rows: list[dict[str, Any]], *, threshold: int = 5) -> list[dict[str, Any]]:
    if len(rows) < threshold:
        return [{"_suppressed": f"n={len(rows)} below threshold {threshold}"}]
    return rows
