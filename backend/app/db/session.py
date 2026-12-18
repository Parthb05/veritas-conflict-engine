"""Async SQLAlchemy engine, session factory, and database health inspection."""

import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


@dataclass(frozen=True)
class DatabaseHealthStatus:
    """Structured database connectivity and pgvector extension diagnostic."""

    connected: bool
    pgvector_enabled: bool
    pgvector_version: str | None
    latency_ms: float
    error: str | None = None


def build_engine(database_url: str | None = None) -> AsyncEngine:
    """Create an async SQLAlchemy engine backed by psycopg v3."""
    settings = get_settings()
    return create_async_engine(
        database_url or settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


engine: AsyncEngine = build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a scoped async SQLAlchemy session."""
    async with AsyncSessionLocal() as session:
        yield session


async def inspect_database_health(db_engine: AsyncEngine | None = None) -> DatabaseHealthStatus:
    """Verify PostgreSQL round-trip connectivity and pgvector installation."""
    target_engine = db_engine or engine
    started = time.perf_counter()
    try:
        async with target_engine.connect() as conn:
            result = await conn.execute(
                text(
                    "SELECT extversion FROM pg_extension WHERE extname = 'vector' LIMIT 1"
                )
            )
            pgvector_version = result.scalar_one_or_none()
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return DatabaseHealthStatus(
            connected=True,
            pgvector_enabled=pgvector_version is not None,
            pgvector_version=pgvector_version,
            latency_ms=elapsed_ms,
        )
    except Exception as exc:  # noqa: BLE001
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return DatabaseHealthStatus(
            connected=False,
            pgvector_enabled=False,
            pgvector_version=None,
            latency_ms=elapsed_ms,
            error=type(exc).__name__,
        )
