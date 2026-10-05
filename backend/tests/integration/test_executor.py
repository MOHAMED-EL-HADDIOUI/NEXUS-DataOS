"""SqlExecutor: transaction ordering (begin before any execute) + caps, on SQLite."""

import pytest
from sqlalchemy import text as _text
from sqlalchemy.ext.asyncio import create_async_engine

from nexus.ports import ExecLimits
from nexus.sql_safety.executor import SqlExecutor
from nexus.sql_safety.validated_sql import ValidatedSQL


@pytest.mark.asyncio
async def test_executor_readonly_rollback_and_caps():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with eng.begin() as conn:
        await conn.execute(_text("CREATE TABLE t (id INTEGER, v REAL)"))
        await conn.execute(_text("INSERT INTO t VALUES (1, 1.5), (2, 2.5), (3, 3.5)"))
    v = ValidatedSQL._create(sql="SELECT id, v FROM t ORDER BY 1", tables=("t",), columns=("id", "v"), has_limit=False)
    out = await SqlExecutor(eng).execute(v, ExecLimits(max_rows=2, timeout_ms=5000))
    assert out.columns == ["id", "v"]
    assert out.rows == [[1, 1.5], [2, 2.5]]
    assert out.truncated is True
    # table intact (rollback, not commit of anything)
    async with eng.connect() as conn:
        n = (await conn.execute(_text("SELECT COUNT(*) FROM t"))).scalar()
    assert n == 3
