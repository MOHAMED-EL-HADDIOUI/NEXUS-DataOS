"""ValidatedSQL opaque type — only constructible via sql_safety pipeline (spec §6.3, P3)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValidatedSQL:
    sql: str
    tables: tuple[str, ...]
    columns: tuple[str, ...]
    has_limit: bool
    estimated_cost: float = 0.0

    @classmethod
    def _create(cls, **kwargs: object) -> ValidatedSQL:
        return cls(**kwargs)  # type: ignore[arg-type]
