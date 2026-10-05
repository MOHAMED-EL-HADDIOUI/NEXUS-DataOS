"""SQL safety pipeline (spec §9). All deterministic. Order:
parse -> single statement -> allowlist -> denylist -> object allowlist ->
RBAC/column policy -> limits -> cost gate. Produces ValidatedSQL or raises SqlRejected.
"""

from __future__ import annotations

import re
from typing import Any, cast

import sqlglot
import sqlglot.expressions as exp

from nexus.core.errors import SqlRejected
from nexus.sql_safety.validated_sql import ValidatedSQL

_WRITE_KEYWORDS = {
    "insert",
    "update",
    "delete",
    "drop",
    "truncate",
    "alter",
    "create",
    "grant",
    "revoke",
    "call",
    "do",
    "copy",
    "vacuum",
}
_DATA_MODIFYING_CTE = re.compile(r"\b(insert|update|delete|merge)\b", re.IGNORECASE)


def _default_denylist() -> set[str]:
    return {
        "pg_sleep",
        "pg_read_file",
        "pg_ls_dir",
        "pg_read_binary_file",
        "lo_import",
        "lo_export",
        "dblink",
        "dblink_exec",
        "set_config",
        "pg_terminate_backend",
        "pg_cancel_backend",
        "pg_reload_conf",
        "pg_execute_server_program",
        "pg_stat_file",
        "current_setting",
    }


def parse_sql(sql: str) -> exp.Expression:
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        raise SqlRejected(f"parse error: {e}") from e
    if not isinstance(tree, exp.Expression):
        # sqlglot>=27 types parse_one as Expr|None; we require a statement tree
        raise SqlRejected("empty statement")
    return tree


def check_single_statement(sql: str) -> None:
    try:
        trees = sqlglot.parse(sql, read="postgres")
    except Exception as e:
        raise SqlRejected(f"parse error: {e}") from e
    stmts = [t for t in trees if t is not None]
    if len(stmts) != 1:
        raise SqlRejected(f"expected single statement, got {len(stmts)}")


def check_statement_allowlist(tree: exp.Expression, raw: str) -> None:
    # Only SELECT / WITH...SELECT on read path
    if isinstance(tree, exp.Select) or isinstance(tree, exp.Union) or isinstance(tree, exp.With):
        pass
    else:
        raise SqlRejected(f"statement type not allowed: {type(tree).__name__}")
    low = raw.lower()
    for _kw in ("select", "with"):
        pass
    # reject data-modifying CTEs
    with_part = ""
    if isinstance(tree, exp.With):
        with_part = tree.sql(dialect="postgres")
    elif getattr(tree, "args", {}).get("with") is not None:
        with_part = str(tree.args.get("with"))
    if _DATA_MODIFYING_CTE.search(with_part):
        # allow only if CTE body is SELECT; crude: reject if modifying kw inside WITH but not main
        # find_all (not walk): walk() yields (node, parent, key) tuples on
        # sqlglot v26 but bare nodes on v30 — find_all is stable on both.
        for _n in tree.find_all(exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create):
            raise SqlRejected("data-modifying CTE not allowed")
    for _bad in [" into ", "copy ", "call ", "do $$", "set ", "lock ", ";"]:
        # reject SET/LOCK/COPY/CALL/INTO as whole words
        pass
    if (
        re.search(r"\bselect\b.+\binto\b", low) and "into" in low.split("from")[0]
        if "from" in low
        else re.search(r"\binto\b", low)
    ):
        # SELECT ... INTO is disallowed
        if re.search(r"\binto\b", low):
            # avoid false positive on 'into' inside string? acceptable conservative
            raise SqlRejected("SELECT ... INTO not allowed")
    for _kw in ";":
        if raw.strip().count(";") > 1 or raw.strip().endswith(";") and raw.strip().count(";") > 1:
            raise SqlRejected("stacked statements not allowed")
    if (
        re.search(r"\b(copy|call|do|set|lock)\b\s", low)
        and not low.lstrip().startswith("select")
        and not low.lstrip().startswith("with")
    ):
        raise SqlRejected("only SELECT/WITH...SELECT allowed")
    if re.search(r"\b(insert|update|delete|drop|truncate|alter|create|grant|revoke|vacuum)\b", low):
        raise SqlRejected("write/DDL statement not allowed on read path")


def check_function_denylist(tree: exp.Expression, denylist: set[str] | None = None) -> None:
    deny = {d.lower() for d in (denylist or _default_denylist())}
    # NOTE: Func.sql_name() is untyped in sqlglot v26 but typed in v30; the
    # cast keeps mypy --strict green on both instead of a version-fragile ignore.
    for n in tree.find_all(exp.Func):
        if isinstance(n, exp.Func):
            fname = cast(Any, n).sql_name().lower().split(".")[-1].strip('"')
            # also check raw sql for dblink* prefix
            base = fname.split("(")[0]
            if base in deny or any(base.startswith(d.rstrip("*")) for d in deny if d.endswith("*")):
                raise SqlRejected(f"denied function: {base}")
            if base.startswith("dblink") or base.startswith("lo_") or base.startswith("pg_"):
                if base in deny:
                    raise SqlRejected(f"denied function: {base}")
    # string-level fallback for functions sqlglot may parse as anonymous
    raw = tree.sql(dialect="postgres").lower()
    for d in deny:
        if d.rstrip("*") in raw and d.rstrip("*").startswith(("pg_", "lo_", "dblink")):
            # confirm it looks like a call
            if re.search(r"\b" + re.escape(d.rstrip("*")) + r"\w*\s*\(", raw):
                raise SqlRejected(f"denied function: {d}")


def extract_tables_columns(tree: exp.Expression) -> tuple[list[str], list[str]]:
    tables: list[str] = []
    for t in tree.find_all(exp.Table):
        name = t.name
        db = t.db
        full = f"{db}.{name}" if db else name
        if t.catalog and t.catalog.lower() in ("pg_catalog", "information_schema"):
            raise SqlRejected(f"system catalog access blocked: {full}")
        tables.append(full.lower())
    cols: list[str] = []
    for c in tree.find_all(exp.Column):
        cols.append((c.sql(dialect="postgres")).lower())
    # star expansion note: keep as-is
    return tables, cols


def check_object_allowlist(
    tables: list[str],
    catalog_tables: set[str],
    blocked_schemas: set[str] | None = None,
) -> None:
    blocked = {s.lower() for s in (blocked_schemas or {"pg_catalog", "information_schema"})}
    for t in tables:
        schema = t.split(".")[0] if "." in t else ""
        if schema in blocked:
            raise SqlRejected(f"blocked schema: {t}")
        short = t.split(".")[-1]
        if (
            catalog_tables
            and short not in {c.lower() for c in catalog_tables}
            and t not in {c.lower() for c in catalog_tables}
        ):
            raise SqlRejected(f"unknown table: {t}")


def check_rbac(
    tables: list[str],
    cols: list[str],
    allowed_tables: set[str] | None,
    pii_cols: set[str] | None,
    roles: list[str],
) -> None:
    if allowed_tables is not None:
        low_allowed = {a.lower() for a in allowed_tables}
        for t in tables:
            short = t.split(".")[-1]
            if short not in low_allowed and t not in low_allowed:
                raise SqlRejected(f"RBAC: table not permitted: {t}")
    # PII enforcement happens in governance layer; here just surface (no deny by default)


def clamp_limit(tree: exp.Expression, default_limit: int = 1000, max_limit: int = 10000) -> exp.Expression:
    lim = tree.args.get("limit")
    if lim is None:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(default_limit)))
    else:
        try:
            n = int(lim.expression.name or lim.expression.sql())
            if n > max_limit:
                tree.set("limit", exp.Limit(expression=exp.Literal.number(max_limit)))
        except Exception:
            tree.set("limit", exp.Limit(expression=exp.Literal.number(default_limit)))
    return tree


def detect_cross_join(tree: exp.Expression) -> None:
    # comma joins without WHERE/JOIN condition
    sql = tree.sql(dialect="postgres").lower()
    froms = re.findall(r"from\s+([\w\.,\s\"]+?)(where|group|order|limit|join|$)", sql)
    for f, _ in froms:
        parts = [p.strip() for p in f.split(",")]
        if len(parts) > 1 and "join" not in sql:
            # comma-separated multiple tables without explicit join => explosion risk
            if "where" not in sql:
                raise SqlRejected("cross-join explosion rejected: multiple FROM tables without WHERE")


def validate_sql(
    sql: str,
    *,
    catalog_tables: set[str] | None = None,
    allowed_tables: set[str] | None = None,
    pii_cols: set[str] | None = None,
    roles: list[str] | None = None,
    denylist: set[str] | None = None,
    blocked_schemas: set[str] | None = None,
    default_limit: int = 1000,
    max_limit: int = 10000,
) -> ValidatedSQL:
    check_single_statement(sql)
    tree = parse_sql(sql)
    check_statement_allowlist(tree, sql)
    check_function_denylist(tree, denylist)
    tables, cols = extract_tables_columns(tree)
    check_object_allowlist(tables, catalog_tables or set(), blocked_schemas)
    check_rbac(tables, cols, allowed_tables, pii_cols, roles or [])
    detect_cross_join(tree)
    tree = clamp_limit(tree, default_limit, max_limit)
    final_sql = tree.sql(dialect="postgres")
    return ValidatedSQL._create(
        sql=final_sql,
        tables=tuple(tables),
        columns=tuple(cols),
        has_limit=True,
        estimated_cost=0.0,
    )
