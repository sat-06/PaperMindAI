"""Pytest fixtures for IndicResearchMind integration and unit tests."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

# Ensure test environment variables are set before importing app modules
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

TEST_UPLOAD_DIR = BACKEND_DIR / "test_uploads"
os.environ["ENVIRONMENT"] = "test"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{BACKEND_DIR / 'test_suite.db'}"
os.environ["JWT_SECRET"] = "test-secret-key-at-least-32-bytes-long-12345"
os.environ["EMBEDDING_MODEL_DIR"] = str(BACKEND_DIR / "models" / "all-MiniLM-L6-v2-onnx")
os.environ["SARVAM_API_KEY"] = "test-sarvam-key"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, engine as app_engine, get_db
from app.main import app
from app.services.paper_service import paper_service


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    get_settings.cache_clear()
    db_file = BACKEND_DIR / "test_suite.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{db_file}{suffix}")
        if p.exists():
            p.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await paper_service.wait_for_background_tasks(timeout=10.0)
    await engine.dispose()
    await app_engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{db_file}{suffix}")
        if p.exists():
            p.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)


@pytest_asyncio.fixture
async def db_session(test_engine):
    session_factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(test_engine):
    session_factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()
