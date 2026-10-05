"""Alembic env (async). URL from DATABASE_URL_META; metadata from nexus.db.models."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, "src")

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from nexus.db.models import Base

config = context.config


def _url() -> str:
    dsn = os.environ.get(
        "DATABASE_URL_META", "postgresql+asyncpg://nexus:nexus@localhost:5433/nexus_meta"
    )
    if dsn.startswith("postgresql://"):
        dsn = dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
    return dsn


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_async_engine(_url())

    async def _run() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(
                lambda sync_conn: context.configure(
                    connection=sync_conn, target_metadata=Base.metadata
                )
            )
            await conn.run_sync(lambda _: context.run_migrations())

    asyncio.run(_run())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
