"""FastAPI application factory and lifecycle management."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import engine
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
from app.utils.memory_monitor import memory_monitor

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting %s (%s) | Startup RSS: %.2f MB | Memory Limit: %d MB",
        settings.APP_NAME,
        settings.ENVIRONMENT,
        memory_monitor.startup_rss_mb,
        settings.MEMORY_LIMIT_MB,
    )
    yield
    await engine.dispose()
    logger.info("Shutdown complete | Peak RSS: %.2f MB", memory_monitor.peak_rss_mb)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Low-memory AI-powered academic research workspace with Indic language support.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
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
