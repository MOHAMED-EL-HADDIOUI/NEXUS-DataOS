"""Connectors: Postgres (read-only) + CSV upload into per-upload Postgres schema (spec §3.1)."""

from __future__ import annotations

import csv
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from nexus.ports import CatalogSnapshot, ExecLimits, ResultSet
from nexus.sql_safety.validated_sql import ValidatedSQL


class PostgresConnector:
    def __init__(self, dsn: str, *, schema: str = "public") -> None:
        self.dsn = dsn
        self.schema = schema
        self._engine: AsyncEngine | None = None

    def _eng(self) -> AsyncEngine:
        if self._engine is None:
            dsn = self.dsn
            if dsn.startswith("postgresql://"):
                dsn = dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
            self._engine = create_async_engine(dsn)
        return self._engine

    async def discover(self) -> CatalogSnapshot:
        eng = self._eng()
        async with eng.connect() as conn:
            res = await conn.execute(
                text(
                    "SELECT table_schema, table_name FROM information_schema.tables "
                    "WHERE table_schema NOT IN ('pg_catalog','information_schema') LIMIT 200"
                )
            )
            tables = [{"schema": r[0], "name": r[1]} for r in res.fetchall()]
        return CatalogSnapshot(tables=tables, version="1")

    async def execute_readonly(self, sql: ValidatedSQL, limits: ExecLimits) -> ResultSet:
        from nexus.sql_safety.executor import SqlExecutor

        return await SqlExecutor(self._eng()).execute(sql, limits)

    async def explain(self, sql_text: str) -> list[dict[str, Any]]:
        """EXPLAIN (FORMAT JSON) for the cost gate (spec §9.8). Read-only."""
        async with self._eng().connect() as conn:
            res = await conn.execute(text("EXPLAIN (FORMAT JSON) " + sql_text))
            row = res.fetchone()
        plan = row[0] if row else []
        return plan if isinstance(plan, list) else [plan]


def _safe_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name).strip("_") or "col"
    return f'"{cleaned[:60]}"'


def ingest_csv_to_sqlite_ddl(csv_path: str, table: str) -> tuple[str, list[dict[str, Any]]]:
    """Parse CSV -> (CREATE TABLE ddl, rows). Loaded into a per-upload Postgres schema."""
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("empty csv")
        rows = list(reader)[:10000]
    cols = ", ".join(f"{_safe_ident(c)} TEXT" for c in (reader.fieldnames or []))
    ddl = f"CREATE TABLE IF NOT EXISTS {_safe_ident(table)} ({cols})"
    return ddl, rows


def csv_postgres_ddl(schema: str, table: str, fieldnames: list[str]) -> str:
    """Per-upload schema DDL so the SQL path stays Postgres-only (spec §3.1)."""
    cols = ", ".join(f"{_safe_ident(c)} TEXT" for c in fieldnames)
    sch, tbl = _safe_ident(schema), _safe_ident(table)
    return f"CREATE SCHEMA IF NOT EXISTS {sch}; CREATE TABLE IF NOT EXISTS {sch}.{tbl} ({cols});"


class RestConnector:
    """Read-only configured source → ingested to a scratch schema (Phase 4+ if time allows)."""

    def __init__(self, base_url: str, *, scratch_schema: str = "rest_scratch") -> None:
        self.base_url = base_url.rstrip("/")
        self.scratch_schema = scratch_schema

    def fetch(self, path: str, *, timeout_s: int = 30) -> list[dict[str, Any]]:
        import httpx

        r = httpx.get(f"{self.base_url}/{path.lstrip('/')}", timeout=timeout_s)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else [data]
