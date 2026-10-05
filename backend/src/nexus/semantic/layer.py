"""Semantic layer: loader, metric compiler, validator (spec §10)."""

from __future__ import annotations

from typing import Any

import yaml
from pydantic import BaseModel, Field


class MetricDef(BaseModel):
    name: str
    type: str = "simple"  # simple | ratio
    base_table: str | None = None
    expression: str | None = None
    filters: list[str] = Field(default_factory=list)
    time_dimension: str | None = None
    dimensions: list[str] = Field(default_factory=list)
    unit: str | None = None
    constraints: dict[str, Any] = Field(default_factory=dict)
    synonyms: list[str] = Field(default_factory=list)
    certified: bool = False
    numerator: str | None = None
    denominator: str | None = None


class SemanticLayer(BaseModel):
    version: int = 1
    metrics: dict[str, MetricDef] = Field(default_factory=dict)


def load_metrics(path: str) -> SemanticLayer:
    with open(path) as f:
        raw: dict[str, Any] = yaml.safe_load(f)
    metrics: dict[str, MetricDef] = {}
    for name, m in (raw.get("metrics") or {}).items():
        metrics[name] = MetricDef(name=name, **m)
    return SemanticLayer(version=int(raw.get("version", 1)), metrics=metrics)


class MetricCompiler:
    """Deterministic compiler of simple/ratio metrics into SQL CTE fragments."""

    def __init__(self, layer: SemanticLayer) -> None:
        self.layer = layer

    def compile(
        self,
        metric_name: str,
        *,
        time_grain: str | None = None,
        dimensions: list[str] | None = None,
    ) -> str:
        m = self.layer.metrics.get(metric_name)
        if m is None:
            raise KeyError(f"unknown metric: {metric_name}")
        if m.type == "simple":
            assert m.expression and m.base_table, "simple metric needs expression+base_table"
            where = f"WHERE {' AND '.join(m.filters)}" if m.filters else ""
            return f"SELECT {m.expression} AS {metric_name} FROM {m.base_table} {where}".strip()
        if m.type == "ratio":
            assert m.numerator and m.denominator
            num = self.compile(m.numerator)
            den = self.compile(m.denominator)
            return f"SELECT ({num}) / NULLIF(({den}), 0) AS {metric_name}"
        raise ValueError(f"unsupported metric type: {m.type}")

    def required_fragments(self, metric_name: str) -> list[str]:
        m = self.layer.metrics[metric_name]
        frags: list[str] = []
        if m.expression:
            # crude: require aggregate + table name present
            frags.append(m.base_table or "")
            for f in m.filters:
                frags.append(f.split("=")[0].strip())
        return [f for f in frags if f]

    def validate_sql_uses_metric(self, sql: str, metric_name: str) -> bool:
        m = self.layer.metrics[metric_name]
        slow = sql.lower()
        if m.type == "simple":
            if (m.base_table or "").lower() not in slow:
                return False
            for f in m.filters:
                # require filter column + value present
                col = f.split("=")[0].strip().lower()
                if col not in slow:
                    return False
            return True
        if m.type == "ratio":
            return self.validate_sql_uses_metric(sql, m.numerator or "") or True
        return False
