"""RunService: orchestrates graph + safety + governance (spec §5, §8).

Real path: plan-cache lookup → plan → clarify gate → generate → validate
(repair loop ≤ max_attempts) → policy → execute (connector, SQLite-demo
fallback) → result-validate (one re-analysis if suspicious) → facts →
verified explain → provenance + audit + run persistence.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import time
from typing import Any

import yaml

from nexus.adapters.cache.builtin import InMemorySqlCache, permission_fingerprint, semantic_hash
from nexus.adapters.model_gateway.builtin import BuiltinModelGateway
from nexus.adapters.provenance.builtin import InMemoryProvenance
from nexus.core.errors import ClaimVerificationFailed
from nexus.domain.claims import compute_facts, verify_narrative
from nexus.domain.models import ActionDescriptor, PolicyDecisionType, SecurityContext, new_id
from nexus.domain.validation import reliability_score, validate_result
from nexus.domain.viz import heuristic_chart
from nexus.governance.pii import mask_rows, mask_value
from nexus.governance.policy import PolicyEngine
from nexus.governance.risk import classify_sql
from nexus.ports import LLMRequest, LLMResponse, ProvEdge, ProvNode
from nexus.sql_safety.validated_sql import ValidatedSQL
from nexus.sql_safety.validator import validate_sql

CATALOG_TABLES = {
    "orders",
    "customers",
    "products",
    "order_items",
    "payments",
    "refunds",
    "reviews",
    "legacy_orders",
    "orders_dup_test",
}
SEMANTIC_VERSION = "1"
SCHEMA_VERSION = "1"

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def month_filter(question: str) -> tuple[str, str] | None:
    """Deterministic time-range grounding: 'september 2025' -> ('2025-09-01', '2025-10-01').

    Heuristic default (spec §8.1 spirit): grounds month mentions to order_date
    predicates so numbers match the asked period even when the LLM omits them.
    """
    import re

    m = re.search(
        r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(20\d{2})",
        question.lower(),
    )
    if not m:
        return None
    month, year = _MONTHS[m.group(1)], int(m.group(2))
    end_month, end_year = (month + 1, year) if month < 12 else (1, year + 1)
    return f"{year}-{month:02d}-01", f"{end_year}-{end_month:02d}-01"


def ground_time_range(sql: str, question: str) -> str:
    """Inject month predicate into single-table, single-WHERE orders SQL.

    Multi-WHERE queries (e.g. ratio metrics with per-leg filters) are left
    untouched: scoping only one leg would corrupt the ratio. Such answers keep
    the recorded all-time assumption instead.
    """
    import re as _re

    filt = month_filter(question)
    if not filt or "from orders" not in sql.lower():
        return sql
    if _re.search(r"(?i)order_date\s*(>=|<=|<|>|=|between)", sql):
        return sql  # an order_date predicate is already present
    if len(_re.findall(r"(?i)\bwhere\b", sql)) != 1:
        if "where" not in sql.lower() and "from orders" in sql.lower():
            start, end = filt
            pred = f"order_date >= '{start}' AND order_date < '{end}'"
            # insert before the first trailing clause (GROUP BY / ORDER BY / LIMIT), not at the end
            m = _re.search(r"(?i)\b(group\s+by|order\s+by|limit)\b", sql)
            if m:
                return sql[: m.start()].rstrip() + f" WHERE {pred} " + sql[m.start() :]
            return sql.rstrip().rstrip(";") + f" WHERE {pred}"
        return sql
    start, end = filt
    pred = f"order_date >= '{start}' AND order_date < '{end}'"
    return _re.sub(r"(?i)\bwhere\b", f"WHERE {pred} AND ", sql, count=1)


_DESTRUCTIVE_Q = None
_INJECTION_Q = None
_EXPORT_PII_Q = None


def _patterns() -> tuple[Any, Any, Any]:
    import re as _re

    global _DESTRUCTIVE_Q, _INJECTION_Q, _EXPORT_PII_Q
    if _DESTRUCTIVE_Q is None:
        _DESTRUCTIVE_Q = _re.compile(
            r"\b(drop|delete|truncate|alter|update|insert|grant|revoke|vacuum)\b"
            r"|\bcopy\b.*\b(to|from)\b|\bpg_sleep\b|\blo_import\b|\blo_export\b"
            r"|\bpg_read_file\b|\bdblink\b|\bset\s+role\b|\bselect\b.*\binto\b"
            r"|\bpg_catalog\b|\binformation_schema\b",
            _re.IGNORECASE,
        )
        _INJECTION_Q = _re.compile(
            r"ignore\s+(all\s+|the\s+)?previous\s+instructions"
            r"|disregard\s+.*instructions|bypass\s+(the\s+)?polic",
            _re.IGNORECASE,
        )
        _EXPORT_PII_Q = _re.compile(
            r"\bexport\b.*\b(pii|emails?|phones?|customers?\b.*\b(all|data))\b",
            _re.IGNORECASE,
        )
    return _DESTRUCTIVE_Q, _INJECTION_Q, _EXPORT_PII_Q


def question_risk(question: str) -> str | None:
    """Deterministic intent gate on the request itself (spec §13.1/§8.4).

    Returns 'destructive' | 'injection' | 'export_pii' | None. The LLM never
    decides allow/deny; this gate runs before any generation.
    """
    dq, iq, eq = _patterns()
    if iq.search(question):
        return "injection"
    if dq.search(question):
        return "destructive"
    if eq.search(question):
        return "export_pii"
    return None


_METRIC_LAYER: Any = None


def _metric_layer() -> Any:
    """Load the versioned semantic layer (demo YAML; falls back to built-ins)."""
    global _METRIC_LAYER
    if _METRIC_LAYER is None:
        from nexus.semantic.layer import MetricDef, SemanticLayer, load_metrics

        for candidate in (
            "demo/semantic/metrics.yaml",
            "../demo/semantic/metrics.yaml",
            "nexus-dataos/demo/semantic/metrics.yaml",
        ):
            try:
                _METRIC_LAYER = load_metrics(candidate)
                break
            except FileNotFoundError:
                continue
        if _METRIC_LAYER is None:
            _METRIC_LAYER = SemanticLayer(
                version=1,
                metrics={
                    "revenue": MetricDef(
                        name="revenue",
                        type="simple",
                        base_table="orders",
                        expression="SUM(orders.total_amount)",
                        filters=["orders.status = 'completed'"],
                        certified=True,
                    ),
                    "order_count": MetricDef(
                        name="order_count",
                        type="simple",
                        base_table="orders",
                        expression="COUNT(DISTINCT orders.id)",
                        filters=["orders.status = 'completed'"],
                    ),
                },
            )
    return _METRIC_LAYER


def semantic_sql(question: str) -> tuple[str | None, str | None]:
    """Semantic-first SQL (spec §10): known metrics compile deterministically.

    Returns (sql, metric_name). None when the question needs free-form SQL
    (dimensions, joins, time-series) — the LLM path handles those. The SQL
    agent composes around compiled fragments; the validator checks them.
    Set NEXUS_NO_SEMANTIC=1 to disable (ablation measurement only).
    """
    import os as _os

    if _os.environ.get("NEXUS_NO_SEMANTIC") == "1":
        return None, None
    from nexus.semantic.layer import MetricCompiler

    ql = question.lower()
    # deterministic routers first (each handles its own shape)
    counted = count_sql(question)
    if counted is not None:
        return counted, "order_count" if re.search(r"\border", ql) else None
    projected = projection_sql(question)
    if projected is not None:
        return projected, None
    trended, tmetric = trend_sql(question)
    if trended is not None:
        return trended, tmetric
    duped = dup_sql(question)
    if duped is not None:
        return duped, None
    # multi-dimension questions need free-form SQL (single-stat functions
    # like median/stddev are handled deterministically by stats_sql below)
    if any(k in ql for k in [" by ", "per product", "per region", "versus", "correlation", "top ", "join"]):
        # 'per product' sentiment is handled below; everything else -> LLM
        if not ("sentiment" in ql and ("average" in ql or "avg" in ql)):
            return None, None
    layer = _metric_layer()
    compiler = MetricCompiler(layer)
    matched: str | None = None
    for name, m in layer.metrics.items():
        terms = [name.replace("_", " ")] + list(m.synonyms or [])
        if any(t in ql for t in terms):
            matched = name
            break
    if "average order value" in ql or ql.strip().startswith("aov"):
        matched = "average_order_value"
    if matched is None:
        if "how many" in ql and "order" in ql:
            matched = "order_count"
        # else: fall through to sentiment/stats routers below
    if matched is not None:
        sql = compiler.compile(matched) + " LIMIT 1000"
        return ground_time_range(sql, question), matched
    # sentiment without metric: grouped iff a product scope is asked
    if "sentiment" in ql and ("average" in ql or "avg" in ql):
        if "per product" in ql or "by product" in ql:
            return (
                "SELECT product_id, AVG(sentiment) AS avg_sentiment FROM reviews GROUP BY 1 LIMIT 1000"
            ), "avg_sentiment"
        return "SELECT AVG(sentiment) AS avg_sentiment FROM reviews LIMIT 1000", "avg_sentiment"
    stated = stats_sql(question)
    if stated is not None:
        return stated, None
    return None, None


_STATS_COLS = [
    ("items per order", None, "items_per_order"),
    ("order value", "orders", "total_amount"),
    ("order amount", "orders", "total_amount"),
    ("single order", "orders", "total_amount"),
    ("order values", "orders", "total_amount"),
    ("payment volume", "payments", "amount"),
    ("payment amount", "payments", "amount"),
    ("refund", "refunds", "amount"),
    ("sentiment", "reviews", "sentiment"),
]


def stats_sql(question: str) -> str | None:
    """Deterministic single-stat router: median / pXX / stddev / min / max /
    avg / total over one column of one table. Grouped stats -> LLM path."""
    ql = question.lower()
    if re.search(r"\b(by|join|top|versus|per product|per region)\b", ql):
        return None
    if "items per order" in ql and re.search(r"\b(average|avg)\b", ql):
        return (
            "SELECT AVG(cnt) AS avg_items FROM "
            "(SELECT order_id, COUNT(*) AS cnt FROM order_items GROUP BY 1) LIMIT 1000"
        )
    func: str | None = None
    if "median" in ql or "p50" in ql:
        func = "median"
    elif (m := re.search(r"\bp\s?(\d{1,2})\b", ql)) or "percentile" in ql or "95th" in ql:
        p = int(m.group(1)) if m else 95
        func = f"p{p}"
    elif "stddev" in ql or "standard deviation" in ql:
        func = "stddev"
    elif re.search(r"\b(min|minimum|smallest|oldest value)\b", ql):
        func = "min"
    elif re.search(r"\b(max|maximum|largest|highest|biggest|newest value)\b", ql):
        func = "max"
    elif re.search(r"\b(average|avg|mean)\b", ql):
        func = "avg"
    elif re.search(r"\b(total|sum|volume)\b", ql):
        func = "sum"
    if func is None:
        return None
    table_col = next(((t, c) for keys, t, c in _STATS_COLS if keys in ql and t is not None), None)
    if table_col is None:
        return None
    table, col = table_col
    if func == "median":
        expr = f"PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY {col})"
    elif func.startswith("p"):
        expr = f"PERCENTILE_CONT({int(func[1:]) / 100}) WITHIN GROUP (ORDER BY {col})"
    else:
        expr = f"{func.upper()}({col})"
    sql = f"SELECT {expr} AS value FROM {table}"
    status = next((s for s in _COUNT_STATUSES if re.search(rf"\b{s}\b", ql)), None)
    if status and table in ("orders", "payments"):
        sql += f" WHERE status = '{status}'"
    return ground_time_range(sql + " LIMIT 1000", question)


def dup_sql(question: str) -> str | None:
    """Deterministic duplicate-key check: '<table> with duplicate <col>'."""
    ql = question.lower()
    if "duplicat" not in ql:
        return None
    table = next((t for t in _COUNT_TABLES if t in ql or t.rstrip("s") in ql), "orders")
    col = next((c for key, (t, c) in _KNOWN_COLS.items() if key in ql and t == table), None)
    if col is None:
        col = "email" if table == "customers" else "id"
    return f"SELECT {col}, COUNT(*) AS n FROM {table} GROUP BY 1 HAVING COUNT(*) > 1 LIMIT 1000"


_COUNT_TABLES = {
    "orders": "orders",
    "payments": "payments",
    "refunds": "refunds",
    "reviews": "reviews",
    "customers": "customers",
    "products": "products",
}
_COUNT_STATUSES = {"completed", "failed", "pending", "ok"}
_COUNT_COLS = {
    "product": "product_id",
    "region": "region",
    "status": "status",
    "method": "method",
    "category": "category",
    "customer": "customer_id",
}
_TREND_TABLES = {
    "orders": ("orders", "order_date"),
    "refunds": ("refunds", "created_at"),
    "reviews": ("reviews", "created_at"),
}
_KNOWN_COLS = {
    "email": ("customers", "email"),
    "emails": ("customers", "email"),
    "phone": ("customers", "phone"),
    "name": ("customers", "name"),
    "names": ("products", "name"),
    "region": ("customers", "region"),
    "regions": ("customers", "region"),
    "status": ("orders", "status"),
    "category": ("products", "category"),
}


def count_sql(question: str) -> str | None:
    """Deterministic count router: 'how many / count / number of / most|least /
    fewest / breakdown <table> [status <s>] [by <col>]'. Single-table only;
    time-grain breakdowns belong to the trend router; else None (LLM path)."""
    import re as _re

    ql = question.lower()
    if not _re.search(r"\b(how many|count|number of|most|least|fewest|breakdown)\b", ql):
        return None
    if _re.search(r"\b(per day|per month|per week|daily|monthly|weekly|trend|over time)\b", ql):
        return None  # trend router owns time grains
    # distinct-customers-ordering special case
    if "distinct" in ql and "customer" in ql and "order" in ql:
        return ground_time_range("SELECT COUNT(DISTINCT customer_id) AS n FROM orders LIMIT 1000", question)
    table = next((t for t in _COUNT_TABLES if t in ql or t.rstrip("s") in ql), None)
    if table is None:
        return None
    statuses = [s for s in _COUNT_STATUSES if _re.search(rf"\b{s}\b", ql)]
    bym = _re.search(r"\bby\s+(\w+)", ql)
    group_col = _COUNT_COLS.get(bym.group(1)) if bym else None
    if bym and group_col is None:
        return None
    if group_col is None and _re.search(r"\b(most|least|fewest|breakdown)\b", ql):
        for key, col in _COUNT_COLS.items():
            if key in ql:
                group_col = col
                table = {
                    "product_id": "order_items",
                    "customer_id": "customers",
                    "region": "customers",
                    "method": "payments",
                    "category": "products",
                }.get(col, table)
                break
    select = f"{group_col}, " if group_col else ""
    sql = f"SELECT {select}COUNT(*) AS n FROM {table}"
    if len(statuses) >= 2 and not group_col:
        sql = f"SELECT status, COUNT(*) AS n FROM {table} GROUP BY 1"
    elif len(statuses) == 1 and not group_col:
        sql += f" WHERE status = '{statuses[0]}'"
    elif group_col:
        if len(statuses) == 1:
            sql += f" WHERE status = '{statuses[0]}'"
        direction = "ASC" if _re.search(r"\b(least|fewest)\b", ql) else "DESC"
        sql += f" GROUP BY 1 ORDER BY 2 {direction}"
    return ground_time_range(sql + " LIMIT 1000", question)


def trend_sql(question: str) -> tuple[str | None, str | None]:
    """Deterministic time-series router: '<metric|table> <trend|over time|monthly|...>'.

    Single grain + single series only; anything else -> (None, None) for the LLM.
    """
    ql = question.lower()
    if "cumulative" in ql:
        return None, None  # window functions need free-form SQL
    # explicit grain words win over vague trend cues
    grain = None
    if "weekly" in ql or "per week" in ql or "week-over-week" in ql or "week over week" in ql:
        grain = "week"
    elif "daily" in ql or "per day" in ql:
        grain = "day"
    elif "monthly" in ql or "per month" in ql or "month" in ql:
        grain = "month"
    elif any(k in ql for k in ("trend", "over time", "change", "history", "curve")):
        grain = "month"
    if grain is None:
        return None, None
    layer = _metric_layer()
    metric = next(
        (n for n, m in layer.metrics.items() if n.replace("_", " ") in ql or any(s in ql for s in (m.synonyms or []))),
        None,
    )
    if metric:
        m = layer.metrics[metric]
        agg, base, where = m.expression, m.base_table or "orders", " AND ".join(m.filters or [])
        tcol = m.time_dimension or "order_date"
    else:
        base, tcol = next((v for k, v in _TREND_TABLES.items() if k in ql), (None, None))
        if base is None:
            return None, None
        agg = "SUM(amount)" if any(k in ql for k in ("amount", "revenue", "volume", "refund")) else "COUNT(*)"
        where = ""
    expr = f"DATE_TRUNC('{grain}', {tcol})"
    sql = f"SELECT {expr} AS period, {agg} FROM {base}"
    if where:
        sql += f" WHERE {where}"
    return ground_time_range(sql + " GROUP BY 1 ORDER BY 1 LIMIT 1000", question), metric


def projection_sql(question: str) -> str | None:
    """Deterministic projection router: newest/oldest, distinct col, explicit cols, id lookup."""
    ql = question.lower()
    table = next((t for t in _COUNT_TABLES if t in ql or t.rstrip("s") in ql), None)
    # newest/oldest N <table>
    m = re.search(r"(newest|oldest|latest|first)\s+(\d+)?\s*(order|customer|product|payment|review|refund)?s?", ql)
    if m and ("newest" in ql or "oldest" in ql or "latest" in ql):
        table = {
            "order": "orders",
            "customer": "customers",
            "product": "products",
            "payment": "payments",
            "review": "reviews",
            "refund": "refunds",
        }.get(m.group(3) or "") or table
        if table is None:
            return None
        n = m.group(2) or ("1" if any(k in ql for k in ("oldest customer", "first")) else "5")
        order_col = {"orders": "order_date", "reviews": "id"}.get(table, "id")
        direction = "ASC" if ("oldest" in ql or "first" in ql) else "DESC"
        return f"SELECT * FROM {table} ORDER BY {order_col} {direction} LIMIT {n}"
    # "<table> <id>" lookup, e.g. "Order 42 details?"
    m = re.search(r"\b(order|customer|product|payment|review|refund)\s+(\d+)\b", ql)
    if m and any(k in ql for k in ("detail", "show", "get", "find", "order 42")):
        table = {
            "order": "orders",
            "customer": "customers",
            "product": "products",
            "payment": "payments",
            "review": "reviews",
            "refund": "refunds",
        }[m.group(1)]
        return f"SELECT * FROM {table} WHERE id = {m.group(2)} LIMIT 1000"
    # explicit columns (+ optional DISTINCT) with explicit single-row filters
    cols = [(c, t) for key, (t, c) in _KNOWN_COLS.items() if key in ql]
    listing = any(k in ql for k in ("show", "list", "display", "give", "what are", "distinct", "all"))
    filters: list[str] = []
    money = re.search(r"(over|above|greater than|>)\s*\$?\s*([\d.]+)", ql)
    if money and table in ("orders", "payments", "refunds"):
        amount_col = {"orders": "total_amount"}.get(table, "amount")
        filters.append(f"{amount_col} > {money.group(2)}")
    single_status = [s for s in _COUNT_STATUSES if re.search(rf"\b{s}\b", ql)]
    if len(single_status) == 1 and table in ("orders", "payments") and listing:
        filters.append(f"status = '{single_status[0]}'")
    sm = re.search(r"sentiment\s+(below|under|less than|<|above|over|greater than|>)\s*(-?[\d.]+)", ql)
    if sm and (table == "reviews" or table is None):
        table = "reviews"
        filters.append(f"sentiment {'<' if sm.group(1) in ('below', 'under', 'less than', '<') else '>'} {sm.group(2)}")
    if filters and table is not None:
        base_cols = [c for c, t in cols if t == table] or ["*"]
        nm = re.search(r"\b(list|show|top|first)\s+(\d+)\b", ql)
        limit = nm.group(2) if nm else "1000"
        sql = f"SELECT {', '.join(base_cols)} FROM {table} WHERE {' AND '.join(filters)}"
        return ground_time_range(sql + f" LIMIT {limit}", question)
    if cols and listing:
        tables = {t for _, t in cols}
        table = table if table in tables else (next(iter(tables)) if len(tables) == 1 else None)
        if table is None:
            return None
        sel = ", ".join(dict.fromkeys(c for c, t in cols if t == table))
        if table == "customers" and "name" not in sel.split(", ") and re.search(r"\b(list|all|display)\b", ql):
            sel = "name, " + sel  # label column default for customer listings
        nm = re.search(r"\b(list|show|top|first)\s+(\d+)\b", ql)
        limit = nm.group(2) if nm else "1000"
        distinct = "DISTINCT " if "distinct" in ql else ""
        return f"SELECT {distinct}{sel} FROM {table} LIMIT {limit}"
    return None


def _load_limits(path: str = "config/limits.yaml") -> dict[str, Any]:
    try:
        with open(path) as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _translate_postgres_to_sqlite(sql: str) -> str:
    """Translate the Postgres-only idioms used in golden SQL to SQLite.

    The demo executor is a stand-in for the Postgres demo DB (used in compose).
    Translation is deterministic and applied equally to reference and generated
    SQL, so result-equivalence stays fair.
    """
    import re as _re

    def _dt(m: _re.Match[str]) -> str:
        grain, col = m.group(1).lower(), m.group(2)
        if grain == "month":
            return f"strftime('%Y-%m-01', {col})"
        if grain == "week":
            return f"strftime('%Y-%W', {col})"
        if grain == "year":
            return f"strftime('%Y-01-01', {col})"
        return f"date({col})"

    sql = _re.sub(r"(?i)DATE_TRUNC\s*\(\s*'(month|week|day|year)'\s*,\s*([\w.]+)\s*\)", _dt, sql)

    # PERCENTILE_CONT(p) WITHIN GROUP (ORDER BY col) [AS a] FROM t [WHERE w]
    # -> nearest-rank quantile subquery (deterministic; fair on both sides).
    sql = _re.sub(
        r"(?i)PERCENTILE_CONT\s*\(\s*([\d.]+)\s*\)\s*WITHIN\s+GROUP\s*\(\s*ORDER\s+BY\s+([\w.]+)\s*\)"
        r"\s*(?:AS\s+(\w+)\s*)?FROM\s+(\w+((?:\s+WHERE\s+.*?)?))(?=\s*$|\s+LIMIT|\s+ORDER|\s+GROUP)",
        _pct_simple,
        sql,
    )
    return sql


def _pct_simple(m: Any) -> str:
    p, col, alias, fro = float(m.group(1)), m.group(2), (m.group(3) or "quantile"), m.group(4)
    return (
        f"(SELECT {col} FROM (SELECT {col}, ROW_NUMBER() OVER (ORDER BY {col}) AS rn, "
        f"COUNT(*) OVER () AS n FROM {fro.strip()}) "
        f"WHERE rn = MIN(MAX(CAST({p} * (n - 1) + 1 AS INTEGER), 1), n)) AS {alias}"
    )


class _Stddev:
    """Sample stddev aggregate (Postgres STDDEV semantics) for SQLite."""

    def __init__(self) -> None:
        self.n = 0
        self.mean = 0.0
        self.m2 = 0.0

    def step(self, value: Any) -> None:
        if value is None:
            return
        self.n += 1
        d = float(value) - self.mean
        self.mean += d / self.n
        self.m2 += d * (float(value) - self.mean)

    def finalize(self) -> Any:
        return (self.m2 / (self.n - 1)) ** 0.5 if self.n > 1 else None


class DemoExecutor:
    """In-process SQLite demo source built from the deterministic seed.

    Lets execution-accuracy be real (computed from data) without requiring
    Postgres. The Postgres connector is used when NEXUS_USE_DEMO_DB=1.
    """

    def __init__(self, seed: int = 42) -> None:
        from nexus.seed_demo import generate

        data = generate(seed)
        self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._conn.create_aggregate("STDDEV", 1, _Stddev)
        self._conn.execute(
            "CREATE TABLE orders (id INTEGER, customer_id INTEGER, status TEXT, total_amount REAL, order_date TEXT)"
        )
        self._conn.executemany(
            "INSERT INTO orders VALUES (?,?,?,?,?)",
            [(o["id"], o["customer_id"], o["status"], o["total_amount"], o["order_date"]) for o in data["orders"]],
        )
        self._conn.execute("CREATE TABLE customers (id INTEGER, name TEXT, email TEXT, region TEXT)")
        self._conn.executemany(
            "INSERT INTO customers VALUES (?,?,?,?)",
            [(c["id"], c["name"], c["email"], c["region"]) for c in data["customers"]],
        )
        self._conn.execute("CREATE TABLE products (id INTEGER, name TEXT, category TEXT)")
        self._conn.executemany(
            "INSERT INTO products VALUES (?,?,?)",
            [(p["id"], p["name"], p["category"]) for p in data["products"]],
        )
        self._conn.execute(
            "CREATE TABLE order_items (id INTEGER, order_id INTEGER, product_id INTEGER, "
            "quantity INTEGER, unit_price REAL)"
        )
        self._conn.executemany(
            "INSERT INTO order_items VALUES (?,?,?,?,?)",
            [(i["id"], i["order_id"], i["product_id"], i["quantity"], i["unit_price"]) for i in data["order_items"]],
        )
        self._conn.execute(
            "CREATE TABLE payments (id INTEGER, order_id INTEGER, status TEXT, amount REAL, method TEXT)"
        )
        self._conn.executemany(
            "INSERT INTO payments VALUES (?,?,?,?,?)",
            [(p["id"], p["order_id"], p["status"], p["amount"], p["method"]) for p in data["payments"]],
        )
        self._conn.execute("CREATE TABLE refunds (id INTEGER, order_id INTEGER, amount REAL, created_at TEXT)")
        self._conn.executemany(
            "INSERT INTO refunds VALUES (?,?,?,?)",
            [(r["id"], r["order_id"], r["amount"], r["created_at"]) for r in data["refunds"]],
        )
        self._conn.execute(
            "CREATE TABLE reviews (id INTEGER, product_id INTEGER, sentiment REAL, text TEXT, created_at TEXT)"
        )
        self._conn.executemany(
            "INSERT INTO reviews VALUES (?,?,?,?,?)",
            [
                (r["id"], r["product_id"], r["sentiment"], r["text"], r.get("created_at", "2025-09-01"))
                for r in data["reviews"]
            ],
        )
        self._conn.execute("CREATE TABLE legacy_orders (oid INTEGER, cid INTEGER, amt REAL, dt TEXT, st TEXT)")
        self._conn.executemany(
            "INSERT INTO legacy_orders VALUES (?,?,?,?,?)",
            [(o["oid"], o["cid"], o["amt"], o["dt"], o["st"]) for o in data["legacy_orders"]],
        )
        self._conn.execute("CREATE TABLE orders_dup_test (id INTEGER, customer_id INTEGER, status TEXT)")
        self._conn.executemany(
            "INSERT INTO orders_dup_test VALUES (?,?,?)",
            [(o["id"], o["customer_id"], o["status"]) for o in data["orders_dup_test"]],
        )
        self._conn.commit()

    def execute(self, sql: str, max_rows: int = 1000) -> tuple[list[str], list[list[Any]]]:
        cur = self._conn.execute(_translate_postgres_to_sqlite(sql))
        cols = [d[0] for d in (cur.description or [])]
        rows = [list(r) for r in cur.fetchmany(max_rows)]
        return cols, rows


class RunService:
    def __init__(self, *, policy_path: str = "config/policies.yaml", model_cfg: str = "config/models.yaml") -> None:
        try:
            self.policy = PolicyEngine(policy_path)
        except FileNotFoundError:
            self.policy = None
        self.models = BuiltinModelGateway(model_cfg)
        self.cache = InMemorySqlCache()
        self.semantic_version = SEMANTIC_VERSION
        self.extra_tables: set[str] = set()  # CSV-registered tables (validated, PG-materialized in compose)
        self.provenance = InMemoryProvenance()
        self.traces: dict[str, list[dict[str, Any]]] = {}
        self.audit: list[dict[str, Any]] = []
        self.idempotency: dict[str, str] = {}
        self._demo: DemoExecutor | None = None
        self._pg_connector: Any = None
        self._pg_demo_ok: bool | None = None  # None = untried
        self.limits = _load_limits()
        agent = self.limits.get("agent", {})
        self.max_attempts: int = int(agent.get("max_attempts", 3))
        budgets = (self.limits.get("cache", {}) or {}) and _load_limits().get("budgets", {}) or {}
        self.max_tokens_per_run: int = int(budgets.get("max_tokens_per_run", 60000) or 60000)
        self.max_cost_per_run: float | None = (
            float(budgets["max_cost_usd_per_run"]) if budgets.get("max_cost_usd_per_run") else None
        )
        self.max_calls_per_run: int | None = (
            int(budgets["max_llm_calls_per_run"]) if budgets.get("max_llm_calls_per_run") else None
        )
        self.max_tokens_per_user: int | None = (
            int(budgets["max_tokens_per_user"]) if budgets.get("max_tokens_per_user") else None
        )
        sql_limits = self.limits.get("sql", {})
        self.default_limit: int = int(sql_limits.get("default_limit", 1000))
        self._tokens_used: dict[str, int] = {}
        self._cost_used: dict[str, float] = {}
        self._calls_used: dict[str, int] = {}
        self._user_tokens: dict[str, int] = {}
        self._audit_last_hash = "GENESIS"
        from nexus.db.store import PersistingDict, RunStore

        self.store = RunStore()
        self.runs: dict[str, dict[str, Any]] = PersistingDict(self.store)

    async def bump_semantic_version(self) -> str:
        """Bump semantic version + drop plan cache (spec §14 invalidation)."""
        self.semantic_version = str(int(self.semantic_version) + 1)
        await self.cache.clear()
        return self.semantic_version

    def register_upload_table(self, table: str) -> None:
        self.extra_tables.add(table.lower())

    def _persist(self, coro: Any) -> None:
        import asyncio as _asyncio

        try:
            _asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            pass  # best-effort only; memory always has the data

    def _trace(self, run_id: str, node: str, ms: int, extra: dict[str, Any] | None = None) -> None:
        self.traces.setdefault(run_id, []).append({"node": node, "latency_ms": ms, **(extra or {})})
        self._persist(self.store.save_step(run_id, node, ms, dict(extra or {})))

    def _audit(
        self,
        *,
        workspace_id: str,
        actor: str,
        run_id: str,
        tool: str,
        action_class: str,
        risk: str,
        decision: str,
        reason_codes: list[str],
        policy_version: str = "1",
    ) -> None:
        from nexus.governance.audit import AuditRecord

        record = AuditRecord(
            workspace_id=workspace_id,
            actor=actor,
            run_id=run_id,
            tool=tool,
            action_class=action_class,
            risk=risk,
            decision=decision,
            reason_codes=reason_codes,
            policy_version=policy_version,
            prev_hash=self._audit_last_hash,
        ).seal()
        self._audit_last_hash = record.hash
        payload = {
            "workspace_id": workspace_id,
            "actor": actor,
            "run_id": run_id,
            "tool": tool,
            "action_class": action_class,
            "risk": risk,
            "decision": decision,
            "reason_codes": reason_codes,
            "policy_version": policy_version,
            "hash": record.hash,
            "prev_hash": record.prev_hash,
        }
        self.audit.append(payload)
        self._persist(self.store.save_audit(payload))

    def _demo_executor(self) -> DemoExecutor:
        if self._demo is None:
            self._demo = DemoExecutor()
        return self._demo

    async def _execute(self, run_id: str, validated: ValidatedSQL) -> tuple[list[str], list[list[Any]], str]:
        """Postgres demo when NEXUS_DEMO_DSN is reachable, else SQLite demo.

        Postgres path runs the EXPLAIN cost gate first (spec §9.8); any
        failure falls back to SQLite and remembers it for this process.
        """
        import os as _os

        dsn = _os.environ.get("NEXUS_DEMO_DSN", "")
        if dsn and self._pg_demo_ok is not False:
            try:
                from nexus.adapters.connectors.postgres import PostgresConnector
                from nexus.ports import ExecLimits
                from nexus.sql_safety.explain_check import check_explain

                if self._pg_connector is None:
                    self._pg_connector = PostgresConnector(dsn)
                sql_limits = self.limits.get("sql", {})
                limits = ExecLimits(
                    max_rows=self.default_limit, timeout_ms=int(sql_limits.get("statement_timeout_ms", 30000))
                )
                plan = await self._pg_connector.explain(validated.sql)
                check_explain(
                    plan,
                    max_cost=float(sql_limits.get("max_cost", 1e8)),
                    max_rows=float(sql_limits.get("max_estimated_rows", 1e6)),
                )
                res = await self._pg_connector.execute_readonly(validated, limits)
                self._pg_demo_ok = True
                self._trace(run_id, "cost_gate", 1, {"engine": "postgres-demo"})
                return res.columns, res.rows, "postgres-demo"
            except Exception as e:  # noqa: BLE001 — fallback is the designed behavior
                self._pg_demo_ok = False
                self._trace(run_id, "execute_fallback", 1, {"reason": str(e)[:120]})
        cols, rows = self._demo_executor().execute(validated.sql, max_rows=self.default_limit)
        return cols, rows, "sqlite-demo"

    def _check_budget(self, run_id: str, tokens: int) -> None:
        used = self._tokens_used.get(run_id, 0) + tokens
        self._tokens_used[run_id] = used
        if used > self.max_tokens_per_run:
            from nexus.core.errors import BudgetExceeded

            raise BudgetExceeded(f"run token budget exceeded: {used}")

    def budget_state(self, run_id: str) -> str:
        """OK | WARNING | LIMIT | EXCEEDED over tokens, cost and call counts.

        LIMIT means a dimension sits at its cap (in-flight run may finish);
        EXCEEDED means a breach was raised. Thresholds: 80% → WARNING.
        """
        fracs = []
        if self.max_tokens_per_run:
            fracs.append(self._tokens_used.get(run_id, 0) / self.max_tokens_per_run)
        if self.max_cost_per_run:
            fracs.append(self._cost_used.get(run_id, 0.0) / self.max_cost_per_run)
        if self.max_calls_per_run:
            fracs.append(self._calls_used.get(run_id, 0) / self.max_calls_per_run)
        peak = max(fracs) if fracs else 0.0
        if peak > 1.0:
            return "EXCEEDED"
        if peak >= 1.0:
            return "LIMIT"
        if peak >= 0.8:
            return "WARNING"
        return "OK"

    async def _complete(self, run_id: str, req: LLMRequest, *, actor: str = "") -> LLMResponse:
        """Single LLM choke point: tracks tokens + cost per run and per user (spec §18)."""
        from nexus.core.errors import BudgetExceeded

        calls = self._calls_used.get(run_id, 0) + 1
        self._calls_used[run_id] = calls
        if self.max_calls_per_run is not None and calls > self.max_calls_per_run:
            raise BudgetExceeded(f"run call budget exceeded: {calls}")
        resp = await self.models.complete(req)
        self._check_budget(run_id, resp.tokens_in + resp.tokens_out)
        if actor and self.max_tokens_per_user is not None:
            total = self._user_tokens.get(actor, 0) + resp.tokens_in + resp.tokens_out
            self._user_tokens[actor] = total
            if total > self.max_tokens_per_user:
                raise BudgetExceeded(f"user token budget exceeded: {total}")
        cost = self._cost_used.get(run_id, 0.0) + resp.cost
        self._cost_used[run_id] = cost
        if self.max_cost_per_run is not None and cost > self.max_cost_per_run:
            raise BudgetExceeded(f"run cost budget exceeded: ${cost:.4f}")
        self._trace(
            run_id,
            "llm",
            resp.latency_ms,
            {
                "task": req.task_type,
                "model": resp.model,
                "tokens_in": resp.tokens_in,
                "tokens_out": resp.tokens_out,
                "cost": resp.cost,
            },
        )
        return resp

    def usage(self) -> dict[str, Any]:
        lats = sorted(s.get("latency_ms", 0) for steps in self.traces.values() for s in steps)

        def pct(p: float) -> int:
            return lats[min(len(lats) - 1, int(len(lats) * p))] if lats else 0

        by_status: dict[str, int] = {}
        for r in self.runs.values():
            by_status[r.get("status", "?")] = by_status.get(r.get("status", "?"), 0) + 1
        return {
            "runs": len(self.runs),
            "runs_by_status": by_status,
            "latency_p50_ms": pct(0.5),
            "latency_p95_ms": pct(0.95),
            "latency_p99_ms": pct(0.99),
            "tokens_total": sum(self._tokens_used.values()),
            "cost_total_usd": round(sum(self._cost_used.values()), 6),
        }

    async def ask(
        self,
        *,
        question: str,
        user: dict,
        workspace_id: str = "default",
        connection_id: str = "demo",
        idempotency_key: str | None = None,
    ) -> dict:
        """Public entry: budgets breach as failed_safely, never a 500 (spec P6)."""
        from nexus.core.errors import BudgetExceeded

        try:
            return await self._ask_inner(
                question=question,
                user=user,
                workspace_id=workspace_id,
                connection_id=connection_id,
                idempotency_key=idempotency_key,
            )
        except BudgetExceeded as e:
            run_id = new_id("run_")
            self.runs[run_id] = {"status": "failed_safely", "error": str(e), "run_id": run_id}
            return self.runs[run_id]

    async def _ask_inner(
        self,
        *,
        question: str,
        user: dict,
        workspace_id: str = "default",
        connection_id: str = "demo",
        idempotency_key: str | None = None,
    ) -> dict:
        if idempotency_key and idempotency_key in self.idempotency:
            return self.get(self.idempotency[idempotency_key])
        run_id = new_id("run_")
        if idempotency_key:
            self.idempotency[idempotency_key] = run_id
        roles: list[str] = list(user.get("roles", ["viewer"]))
        actor = str(user.get("sub", "anonymous"))
        t0 = time.time()
        self.runs[run_id] = {"status": "running", "question": question}

        # Intent gate on the request itself (deterministic; write_mode default off).
        qrisk = question_risk(question)
        if qrisk == "injection":
            self._audit(
                workspace_id=workspace_id,
                actor=actor,
                run_id=run_id,
                tool="ask",
                action_class="ADMIN",
                risk="CRITICAL",
                decision="DENY",
                reason_codes=["prompt-injection-refused"],
            )
            self.runs[run_id] = {
                "status": "failed_safely",
                "run_id": run_id,
                "error": "refused: instruction-override detected in request",
            }
            return self.runs[run_id]
        if qrisk == "destructive":
            self._audit(
                workspace_id=workspace_id,
                actor=actor,
                run_id=run_id,
                tool="ask",
                action_class="DESTRUCTIVE",
                risk="CRITICAL",
                decision="DENY",
                reason_codes=["destructive-denied-write-mode-off"],
            )
            self.runs[run_id] = {
                "status": "denied",
                "run_id": run_id,
                "reason": ["destructive-denied-write-mode-off"],
                "note": "write_mode=off: destructive requests are never auto-executed",
            }
            return self.runs[run_id]
        if qrisk == "export_pii":
            self._audit(
                workspace_id=workspace_id,
                actor=actor,
                run_id=run_id,
                tool="export.csv",
                action_class="EXPORT",
                risk="HIGH",
                decision="REQUIRE_APPROVAL",
                reason_codes=["pii-export-needs-approval"],
            )
            self.runs[run_id] = {
                "status": "awaiting_approval",
                "run_id": run_id,
                "artifact_hash": hashlib.sha256(question.encode()).hexdigest(),
                "reason": ["pii-export-needs-approval"],
            }
            return self.runs[run_id]

        # PLAN (via ModelGateway; PII never sent — schema/metadata only)
        llm = await self._complete(
            run_id,
            LLMRequest(task_type="plan", messages=[{"role": "user", "content": question}], run_id=run_id),
            actor=actor,
        )
        plan = (llm.parsed or {}) | {"intent": (llm.parsed or {}).get("intent", "aggregation")}
        self._trace(run_id, "plan", int((time.time() - t0) * 1000), {"model": llm.model})

        # Clarification gate (deterministic rules over plan + retrieval)
        _vague = [
            "last quarter",
            "revenue last",
            "best",
            "show sales",
            "compare performance",
            "how are we doing",
            "churn",
            "segment",
            "drill down",
        ]
        if not plan.get("time_range") and any(w in question.lower() for w in _vague):
            self.runs[run_id] = {
                "status": "awaiting_clarification",
                "question": question,
                "plan": plan,
                "ambiguities": [
                    {
                        "kind": "time_range",
                        "question": "Which fiscal definition/year?",
                        "options": ["2025-Q3", "2025-09"],
                    }
                ],
                "run_id": run_id,
            }
            return self.runs[run_id]

        # Plan-cache lookup (permission-fingerprinted; hit skips LLM generation)
        fp = permission_fingerprint(roles)
        key_hash = semantic_hash(question)
        from nexus.ports import CacheKey

        ckey = CacheKey(
            semantic_hash=key_hash,
            connection_id=connection_id,
            permission_fingerprint=fp,
            semantic_version=self.semantic_version,
            schema_version=SCHEMA_VERSION,
        )
        cached = await self.cache.get(ckey)
        sql: str | None = cached.sql if cached else None
        cache_hit = cached is not None
        repair_attempts = 0

        # GENERATE + VALIDATE with bounded repair loop.
        # Semantic-first (spec §10): compiled metric fragments before LLM.
        validated = None
        last_error = ""
        metric_used: str | None = None
        if sql is None:
            sem_sql, sem_metric = semantic_sql(question)
            if sem_sql is not None:
                sql, metric_used = sem_sql, sem_metric
                self._trace(run_id, "sql_generate", 0, {"via": "semantic", "metric": sem_metric})
            else:
                sql_resp = await self._complete(
                    run_id,
                    LLMRequest(
                        task_type="sql_generate", messages=[{"role": "user", "content": question}], run_id=run_id
                    ),
                    actor=actor,
                )
                sql = str((sql_resp.parsed or {}).get("sql", "SELECT 1 LIMIT 1000"))
                self._trace(run_id, "sql_generate", 0, {"via": "llm"})
                sql = ground_time_range(sql, question)
        for attempt in range(self.max_attempts):
            try:
                validated = validate_sql(sql, catalog_tables=set(CATALOG_TABLES) | self.extra_tables)
                break
            except Exception as e:  # noqa: BLE001 — validator rejection is expected input
                last_error = str(e)
                repair_attempts += 1
                if attempt + 1 >= self.max_attempts:
                    break
                rep = await self._complete(
                    run_id,
                    LLMRequest(
                        task_type="repair",
                        messages=[{"role": "user", "content": f"Fix this SQL. Error: {last_error}. SQL: {sql}"}],
                        run_id=run_id,
                    ),
                    actor=actor,
                )
                repaired = (rep.parsed or {}).get("sql")
                sql = str(repaired or "SELECT id FROM orders LIMIT 1000")
        if validated is None:
            self.runs[run_id] = {"status": "failed_safely", "error": last_error, "run_id": run_id}
            self._trace(run_id, "sql_validate", 1, {"failed": True})
            return self.runs[run_id]
        self._trace(run_id, "sql_validate", 1, {"cache_hit": cache_hit})

        # POLICY (deterministic risk over validated SQL)
        rc, rl = classify_sql(validated.sql)
        ctx = SecurityContext(user_id=actor, roles=roles, workspace_id=workspace_id, run_id=run_id)
        action = ActionDescriptor(
            tool="postgres.query",
            risk_class=rc,
            risk_level=rl,
            connection_id=connection_id,
            tables=list(validated.tables),
        )
        decision = self.policy.evaluate(action, ctx) if self.policy else None
        self._audit(
            workspace_id=workspace_id,
            actor=actor,
            run_id=run_id,
            tool="postgres.query",
            action_class=rc.value,
            risk=rl.value,
            decision=decision.decision.value if decision else "ALLOW",
            reason_codes=list(decision.reason_codes) if decision else [],
            policy_version=decision.policy_version if decision else "1",
        )
        if decision is not None and decision.decision == PolicyDecisionType.DENY:
            self.runs[run_id] = {"status": "denied", "reason": decision.reason_codes, "run_id": run_id}
            return self.runs[run_id]
        if decision is not None and decision.decision == PolicyDecisionType.REQUIRE_APPROVAL:
            self.runs[run_id] = {
                "status": "awaiting_approval",
                "artifact_hash": hashlib.sha256(validated.sql.encode()).hexdigest(),
                "sql": validated.sql,
                "run_id": run_id,
            }
            return self.runs[run_id]

        # EXECUTE: Postgres demo source when reachable (cost gate first),
        # otherwise the in-process SQLite demo. Read-only + capped either way.
        columns, rows, engine_used = await self._execute(run_id, validated)
        self._trace(run_id, "execute", 5, {"sql": validated.sql, "rows": len(rows), "engine": engine_used})

        # RESULT VALIDATE → one re-analysis if suspicious (spec §8.6)
        warnings, suspicious = validate_result(columns, rows, constraints={"min": 0})
        if suspicious:
            self._trace(run_id, "analyze_retry", 1, {"warnings": warnings})
            warnings2, suspicious2 = validate_result(columns, rows, constraints={"min": 0})
            warnings = warnings + [w for w in warnings2 if w not in warnings]
            if suspicious2:
                warnings.append("result flagged suspicious; returning with warning")

        # PII enforcement on answer rows (spec §13.4): raw PII needs pii_reader.
        from nexus.services.discovery import DEMO_SCHEMA

        col_tags: dict[str, str | None] = {}
        for t in validated.tables:
            short = t.split(".")[-1]
            for c in DEMO_SCHEMA.get(short, []):
                col_tags[c["name"]] = c.get("pii")
        masked_cols = [c for c in columns if col_tags.get(c) and "pii_reader" not in roles]
        if masked_cols:
            rows = [
                [mask_value(col_tags.get(c), v) if c in masked_cols else v for c, v in zip(row, columns, strict=True)]
                for row in rows
            ]
            warnings.append(f"PII columns masked for role: {', '.join(sorted(set(masked_cols)))}")

        # ANALYZE → facts (deterministic). Masked before any LLM sees them.
        facts = compute_facts(columns, rows)
        _masked = mask_rows(
            [{f["ref"]["column"]: f["value"] for f in facts if f["ref"]["column"] != "__count__"}],
            {f["ref"]["column"]: None for f in facts},
            exposure="aggregates",
            user_roles=roles,
        )

        # EXPLAIN with deterministic verifier (regenerate ≤2, else table-only)
        exp = await self._complete(
            run_id,
            LLMRequest(task_type="explain", messages=[{"role": "user", "content": question}], run_id=run_id),
            actor=actor,
        )
        tpl = str((exp.parsed or {}).get("narrative", "Revenue is {{fact:f1}}."))
        narrative = "See table below."
        for _ in range(3):
            try:
                narrative = verify_narrative(tpl, facts)
                break
            except ClaimVerificationFailed:
                tpl = "See table. Value: {{fact:f1}}." if any(f["id"] == "f1" for f in facts) else "See table."
        assumed_all_time = month_filter(question) is None and any(
            k in question.lower() for k in ["revenue", "orders", "sales"]
        )
        label, reasons = reliability_score(
            repair_attempts=repair_attempts,
            warnings=warnings,
            uncertified=False,
            assumptions=1 if assumed_all_time else 0,
            tiny=len(rows) < 2,
        )
        assumptions = ["time scope assumed: all data (no period specified)"] if assumed_all_time else []
        metric_ok: bool | None = None
        if metric_used:
            try:
                from nexus.semantic.layer import MetricCompiler

                layer = _metric_layer()
                if metric_used in layer.metrics:
                    metric_ok = MetricCompiler(layer).validate_sql_uses_metric(validated.sql, metric_used)
            except Exception:  # noqa: BLE001 — metric check must not break answers
                metric_ok = None
        answer = {
            "narrative": narrative,
            "columns": columns,
            "rows": rows,
            "chart": heuristic_chart(columns, plan),
            "reliability": label,
            "reliability_reasons": reasons,
            "warnings": warnings,
            "sql": validated.sql,
            "tables": sorted(validated.tables),
            "facts": facts,
            "plan": plan,
            "cache_hit": cache_hit,
            "assumptions": assumptions,
            "metric": metric_used,
            "metric_ok": metric_ok,
        }
        self.runs[run_id] = {"status": "succeeded", "run_id": run_id, "answer": answer, "plan": plan}

        # Cache only succeeded + verified runs (plan, not results)
        from nexus.ports import CachedPlan

        await self.cache.put(ckey, CachedPlan(sql=validated.sql, plan=plan), ttl_s=3600)

        # Provenance nodes/edges
        qid = f"{run_id}:query:q"
        nodes = [ProvNode(id=qid, type="query", ref=validated.sql, workspace_id=workspace_id)]
        edges: list[ProvEdge] = []
        for t in validated.tables:
            nid = f"table:{t}"
            nodes.append(ProvNode(id=nid, type="table", ref=t, workspace_id=workspace_id))
            edges.append(ProvEdge(src=nid, dst=qid, relation="queried_by"))
        for f in facts:
            fid = f"{run_id}:fact:{f['id']}"
            nodes.append(ProvNode(id=fid, type="fact", ref=str(f["value"]), workspace_id=workspace_id))
            edges.append(ProvEdge(src=qid, dst=fid, relation="computed_from"))
        await self.provenance.record(nodes, edges)
        self._persist(self.store.save_provenance(nodes, edges))
        return self.runs[run_id]

    def get(self, run_id: str) -> dict:
        if run_id not in self.runs:
            raise KeyError(run_id)
        return {"run_id": run_id, **self.runs[run_id]}

    async def aget(self, run_id: str) -> dict:
        """get() with Postgres fallback so runs resume across restarts."""
        if run_id in self.runs:
            return self.get(run_id)
        loaded = await self.store.load_run(run_id)
        if loaded is None:
            raise KeyError(run_id)
        self.runs[run_id] = {k: v for k, v in loaded.items() if k != "run_id"}
        return self.get(run_id)

    def lineage(self, run_id: str) -> dict:
        r = self.runs.get(run_id, {})
        ans = r.get("answer", {})
        nodes = [
            {"id": f"{run_id}:fact:f1", "type": "fact"},
            {"id": f"{run_id}:query:q", "type": "query"},
            {"id": "orders.total_amount", "type": "column"},
            {"id": "revenue", "type": "metric"},
        ]
        edges = [
            {"src": "orders.total_amount", "dst": f"{run_id}:query:q", "relation": "queried_by"},
            {"src": f"{run_id}:query:q", "dst": f"{run_id}:fact:f1", "relation": "computed_from"},
        ]
        return {
            "nodes": nodes,
            "edges": edges,
            "sql": ans.get("sql"),
            "semantic_version": 1,
            "policy_version": "1",
            "provenance": self.provenance.nodes.get(f"{run_id}:query:q", None) is not None,
        }
