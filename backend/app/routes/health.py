"""Health check and administrator-only memory diagnostics routes."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_admin_user
from app.models.user import User
from app.schemas.media import HealthResponse, LivenessResponse
from app.services.embedding_service import embedding_service
from app.utils.memory_monitor import memory_monitor

router = APIRouter(prefix="/api/health", tags=["Health & Diagnostics"])


@router.get("/live", response_model=LivenessResponse)
async def liveness_check():
    """Lightweight liveness probe with zero DB, ONNX, or PDF overhead."""
    settings = get_settings()
    return LivenessResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        timestamp=datetime.now(UTC).isoformat(),
    )


async def _build_readiness_payload(db: AsyncSession) -> tuple[bool, HealthResponse]:
    settings = get_settings()
    db_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    payload = HealthResponse(
        status="healthy" if db_ok else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database_connected=db_ok,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        storage_provider="local",
        timestamp=datetime.now(UTC).isoformat(),
    )
    return db_ok, payload


@router.get("/ready", response_model=HealthResponse)
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """Readiness probe verifying database connectivity for normal traffic."""
    db_ok, payload = await _build_readiness_payload(db)
    if not db_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload


@router.get("", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    _, payload = await _build_readiness_payload(db)
    return payload


@router.get("/diagnostics")
async def memory_diagnostics(admin_user: User = Depends(get_admin_user)):
    """Administrator-only endpoint exposing RSS memory & subsystem benchmarks."""
    snapshot = memory_monitor.snapshot()
    snapshot["embedding_model_loaded"] = embedding_service.is_loaded
    snapshot["requested_by"] = admin_user.email
    return snapshot
