"""Read-only executor: dedicated role, read-only txn, timeouts, result caps, rollback (spec §9.9)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from nexus.ports import ExecLimits, ResultSet
from nexus.sql_safety.validated_sql import ValidatedSQL


class SqlExecutor:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def execute(self, sql: ValidatedSQL, limits: ExecLimits) -> ResultSet:
        # Begin FIRST: any execute() autobegins, after which explicit begin() fails.
        async with self._engine.connect() as conn:
            trans = await conn.begin()
            try:
                if conn.dialect.name == "postgresql":
                    await conn.execute(text(f"SET LOCAL statement_timeout = {int(limits.timeout_ms)}"))
                    await conn.execute(text("SET LOCAL default_transaction_read_only = on"))
                res = await conn.execute(text(sql.sql))
                cols = list(res.keys())
                rows: list[list[Any]] = []
                for r in res.fetchall():
                    rows.append(list(r))
                    if len(rows) >= limits.max_rows:
                        break
                await trans.rollback()  # read-only path always rolls back
            except Exception:
                try:
                    await trans.rollback()
                except Exception:
                    pass
                raise
        truncated = len(rows) >= limits.max_rows
        return ResultSet(columns=cols, rows=rows, row_count=len(rows), truncated=truncated)
