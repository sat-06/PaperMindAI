"""FastAPI application factory and lifecycle management."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import engine, ensure_migrations_up_to_date
from app.core.logging import configure_logging
from app.routes import (
    audio,
    auth,
    chat,
    comparison,
    dashboard,
    health,
    ocr,
    papers,
    reports,
    research_gaps,
    search,
    summary,
    translation,
)
from app.services.paper_service import paper_service
from app.utils.memory_monitor import memory_monitor

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ENVIRONMENT != "test":
        try:
            await ensure_migrations_up_to_date()
        except Exception:
            logger.exception("Startup database migration failed")
            raise
        try:
            await paper_service.recover_stale_jobs()
        except Exception:
            logger.exception("Failed recovering interrupted processing jobs on startup")

    logger.info(
        "Starting %s (%s) | Startup RSS: %.2f MB | Memory Limit: %d MB",
        settings.APP_NAME,
        settings.ENVIRONMENT,
        memory_monitor.startup_rss_mb,
        settings.MEMORY_LIMIT_MB,
    )
    yield
    await paper_service.cancel_background_tasks()
    await engine.dispose()
    logger.info("Shutdown complete | Peak RSS: %.2f MB", memory_monitor.peak_rss_mb)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Low-memory AI-powered academic research workspace with Indic language support.",
        lifespan=lifespan,
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Handle inside FastAPI so CORSMiddleware attaches Access-Control-Allow-Origin headers
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        detail = str(exc) if settings.DEBUG else "An unexpected internal server error occurred."
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": detail},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Visitor-Id"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(papers.router)
    app.include_router(chat.router)
    app.include_router(summary.router)
    app.include_router(comparison.router)
    app.include_router(research_gaps.router)
    app.include_router(search.router)
    app.include_router(ocr.router)
    app.include_router(translation.router)
    app.include_router(audio.router)
    app.include_router(reports.router)

    return app


app = create_app()
