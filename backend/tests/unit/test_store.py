"""Persistence tests: RunStore against SQLite (aiosqlite) + memory fallback."""

import pytest

from nexus.db.models import Base
from nexus.db.store import PersistingDict, RunStore


@pytest.mark.asyncio
async def test_store_roundtrip_sqlite(tmp_path):
    from sqlalchemy.ext.asyncio import create_async_engine

    url = f"sqlite+aiosqlite:///{tmp_path}/meta.db"
    eng = create_async_engine(url)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    store = RunStore(dsn=url)
    store._engine = eng
    store._pg_ok = True
    await store.save_run(
        {"run_id": "run_x", "status": "succeeded", "question": "q?", "plan": {}, "answer": {"narrative": "hi"}}
    )
    loaded = await store.load_run("run_x")
    assert loaded and loaded["status"] == "succeeded"
    assert await store.load_run("missing") is None
    await store.save_audit(
        {
            "actor": "t",
            "run_id": "run_x",
            "tool": "ask",
            "action_class": "READ",
            "risk": "LOW",
            "decision": "ALLOW",
            "reason_codes": [],
            "policy_version": "1",
        }
    )
    await store.save_step("run_x", "plan", 5, {})
    from nexus.ports import ProvEdge, ProvNode

    await store.save_provenance(
        [ProvNode(id="a", type="table", ref="orders")], [ProvEdge(src="a", dst="b", relation="queried_by")]
    )


@pytest.mark.asyncio
async def test_store_unreachable_stays_memory():
    store = RunStore(dsn="postgresql+asyncpg://127.0.0.1:1/nope")
    await store.save_run({"run_id": "r", "status": "succeeded"})
    assert await store.load_run("r") is None
    assert store._pg_ok is False


def test_persisting_dict_schedules_but_never_raises():
    store = RunStore(dsn="")
    d: dict = PersistingDict(store)
    d["run_1"] = {"status": "succeeded", "question": "q"}
    assert d["run_1"]["status"] == "succeeded"
