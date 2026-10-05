"""Async engine/session factory for the metadata DB + demo source DB (spec §4).

Metadata DB and demo *source* DB are separate instances. Credentials live only
here and in connector execution services — never in prompts (spec P2).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from nexus.core.settings import settings
from nexus.db.models import Base

_meta_engine: AsyncEngine | None = None
_demo_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _normalize_dsn(dsn: str) -> str:
    if dsn.startswith("postgresql://") and "+asyncpg" not in dsn:
        return dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
    return dsn


def get_meta_engine() -> AsyncEngine:
    global _meta_engine
    if _meta_engine is None:
        _meta_engine = create_async_engine(_normalize_dsn(settings.database_url_meta))
    return _meta_engine


def get_demo_engine() -> AsyncEngine:
    global _demo_engine
    if _demo_engine is None:
        _demo_engine = create_async_engine(_normalize_dsn(settings.database_url_demo_async))
    return _demo_engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_meta_engine(), expire_on_commit=False)
    return _session_factory


async def init_meta_db() -> None:
    async with get_meta_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@asynccontextmanager
async def meta_session() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session
