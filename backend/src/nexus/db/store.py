"""Write-through persistence (spec §8.3): memory always; Postgres when reachable.

Reads check memory first, then Postgres, so runs resume across restarts in
compose. Failures (no DB in CI) disable the PG path silently and stay
memory-only. Never raises.
"""

from __future__ import annotations

import os
from typing import Any

from sqlalchemy import insert, select, update

from nexus.domain.models import new_id


class PersistingDict(dict):
    """dict that write-through persists run payloads on assignment (spec §8.3).

    Covers every outcome site in RunService without touching each one.
    Never raises; memory is always authoritative in-process.
    """

    def __init__(self, store: RunStore) -> None:
        super().__init__()
        self._store = store

    def __setitem__(self, key: str, value: dict[str, Any]) -> None:
        super().__setitem__(key, value)
        if isinstance(value, dict) and value.get("status") != "running":
            import asyncio as _asyncio

            try:
                payload = {"run_id": key, **value}
                _asyncio.get_running_loop().create_task(self._store.save_run(payload))
            except RuntimeError:
                pass

    def get_run(self, key: str) -> dict[str, Any] | None:
        value = self.get(key)
        return value if isinstance(value, dict) else None


class RunStore:
    def __init__(self, dsn: str | None = None) -> None:
        self.dsn = dsn or os.environ.get("DATABASE_URL_META", "")
        if self.dsn.startswith("postgresql://"):
            self.dsn = self.dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
        self._engine: Any = None
        self._pg_ok: bool | None = None  # None = untried

    def _engine_or_none(self) -> Any:
        if self._pg_ok is False or not self.dsn:
            return None
        if self._engine is None:
            try:
                from sqlalchemy.ext.asyncio import create_async_engine

                self._engine = create_async_engine(self.dsn, connect_args={"timeout": 2}, pool_pre_ping=False)
            except Exception:
                self._pg_ok = False
                return None
        return self._engine

    async def _exec(self, stmt: Any) -> bool:
        eng = self._engine_or_none()
        if eng is None:
            return False
        try:
            async with eng.begin() as conn:
                await conn.execute(stmt)
            self._pg_ok = True
            return True
        except Exception:
            self._pg_ok = False
            return False

    async def save_run(self, run: dict[str, Any]) -> None:
        from nexus.db.models import Run

        rid = str(run.get("run_id") or run.get("id") or new_id("run_"))
        row = {
            "id": rid,
            "workspace_id": run.get("workspace_id", "default"),
            "status": run.get("status", "running"),
            "question": run.get("question", ""),
            "plan": run.get("plan", {}),
            "answer": run.get("answer", {}),
            "reliability": ((run.get("answer") or {}).get("reliability") or "medium"),
        }
        upd = update(Run).where(Run.id == rid).values(**row)
        eng = self._engine_or_none()
        if eng is None:
            return
        try:
            async with eng.begin() as conn:
                res = await conn.execute(upd)
                # rowcount is -1 on SQLite when undetermined -> treat <= 0 as "insert"
                if (res.rowcount or 0) <= 0:
                    await conn.execute(insert(Run).values(**row))
            self._pg_ok = True
        except Exception:
            self._pg_ok = False

    async def load_run(self, run_id: str) -> dict[str, Any] | None:
        from nexus.db.models import Run

        eng = self._engine_or_none()
        if eng is None:
            return None
        try:
            async with eng.connect() as conn:
                res = await conn.execute(select(Run).where(Run.id == run_id))
                m = res.mappings().first()
            if m is None:
                return None
            self._pg_ok = True
            return {
                "run_id": m["id"],
                "workspace_id": m["workspace_id"],
                "status": m["status"],
                "question": m["question"],
                "plan": m["plan"] or {},
                "answer": m["answer"] or {},
                "reliability": m["reliability"],
            }
        except Exception:
            self._pg_ok = False
            return None

    async def save_step(self, run_id: str, node: str, ms: int, extra: dict[str, Any]) -> None:
        from nexus.db.models import RunStep

        await self._exec(
            insert(RunStep).values(
                id=new_id("step_"),
                workspace_id="default",
                run_id=run_id,
                node=node,
                latency_ms=ms,
                tokens_in=int(extra.pop("tokens_in", 0) or 0),
                tokens_out=int(extra.pop("tokens_out", 0) or 0),
                cost=float(extra.pop("cost", 0.0) or 0.0),
            )
        )

    async def save_audit(self, record: dict[str, Any]) -> None:
        from nexus.db.models import AuditLog

        await self._exec(
            insert(AuditLog).values(
                id=new_id("audit_"),
                workspace_id=record.get("workspace_id", "default"),
                actor=record.get("actor", ""),
                run_id=record.get("run_id", ""),
                tool=record.get("tool", ""),
                action_class=record.get("action_class", ""),
                risk=record.get("risk", ""),
                decision=record.get("decision", ""),
                reason_codes=record.get("reason_codes", []),
                policy_version=record.get("policy_version", "1"),
                artifact_hash=record.get("artifact_hash", ""),
            )
        )

    async def save_provenance(self, nodes: list[Any], edges: list[Any]) -> None:
        from nexus.db.models import ProvEdge, ProvNode

        eng = self._engine_or_none()
        if eng is None:
            return
        try:
            name = getattr(getattr(eng, "dialect", None), "name", "")
            stmts: list[Any] = []
            for n in nodes:
                values = {
                    "id": str(n.id)[:128],
                    "workspace_id": getattr(n, "workspace_id", "default"),
                    "type": n.type,
                    "ref": str(n.ref)[:2000],
                }
                if name == "postgresql":
                    from sqlalchemy.dialects.postgresql import insert as pg_insert

                    stmts.append(pg_insert(ProvNode).values(**values).on_conflict_do_nothing())
                else:
                    stmt = insert(ProvNode).values(**values)
                    stmts.append(stmt.prefix_with("OR IGNORE") if name == "sqlite" else stmt)
            for e in edges:
                stmts.append(
                    insert(ProvEdge).values(
                        id=new_id("edge_"),
                        workspace_id="default",
                        src=str(e.src)[:128],
                        dst=str(e.dst)[:128],
                        relation=e.relation,
                    )
                )
            async with eng.begin() as conn:
                for stmt in stmts:
                    await conn.execute(stmt)
            self._pg_ok = True
        except Exception:
            self._pg_ok = False
