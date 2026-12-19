"""Async SQLAlchemy engine, session management, and startup migration runner."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def _configure_sqlite_connection(dbapi_connection, _connection_record) -> None:
    """Enable WAL mode, busy timeout, and foreign keys for concurrent SQLite access."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def build_engine(database_url: str | None = None) -> AsyncEngine:
    """Create an async SQLAlchemy engine tuned for low memory usage."""
    settings = get_settings()
    url = database_url or settings.async_database_url
    if url.startswith("sqlite"):
        sqlite_engine = create_async_engine(
            url,
            echo=settings.DEBUG,
            poolclass=NullPool,
            connect_args={"check_same_thread": False, "timeout": 15},
        )
        event.listen(sqlite_engine.sync_engine, "connect", _configure_sqlite_connection)
        return sqlite_engine
    return create_async_engine(
        url,
        echo=settings.DEBUG,
        pool_size=5,
        max_overflow=3,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


engine: AsyncEngine = build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


def run_migrations() -> None:
    """Run Alembic migrations to head idempotently without overwriting existing data."""
    from alembic import command
    from alembic.config import Config

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_ini = backend_dir / "alembic.ini"
    alembic_dir = backend_dir / "alembic"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_dir))
    command.upgrade(cfg, "head")


async def ensure_migrations_up_to_date() -> None:
    """Skip importing Alembic on startup if the single known head revision is already applied."""
    backend_dir = Path(__file__).resolve().parents[2]
    versions_dir = backend_dir / "alembic" / "versions"
    migration_files = [
        p for p in versions_dir.glob("*.py") if p.name != "__init__.py"
    ]
    if len(migration_files) == 1:
        expected_rev = migration_files[0].stem
        try:
            async with engine.connect() as conn:
                row = (
                    await conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
                ).scalar_one_or_none()
            if row == expected_rev:
                return
        except Exception:
            pass

    import asyncio

    await asyncio.to_thread(run_migrations)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a scoped async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
