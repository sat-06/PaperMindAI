"""Lightweight RSS memory monitor and budget enforcement for Render Free."""

from __future__ import annotations

import gc
import logging
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Iterator

import psutil
from fastapi import HTTPException, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _read_rss_mb() -> float:
    process = psutil.Process(os.getpid())
    return round(process.memory_info().rss / (1024 * 1024), 2)


@dataclass
class OperationMemoryStats:
    last_rss_mb: float = 0.0
    peak_rss_mb: float = 0.0
    last_delta_mb: float = 0.0
    invocations: int = 0


@dataclass
class MemoryMonitor:
    """Tracks process RSS and per-subsystem memory usage."""

    startup_rss_mb: float = field(default_factory=_read_rss_mb)
    peak_rss_mb: float = 0.0
    operations: dict[str, OperationMemoryStats] = field(
        default_factory=lambda: {
            "embedding": OperationMemoryStats(),
            "pdf": OperationMemoryStats(),
            "ocr": OperationMemoryStats(),
            "faiss": OperationMemoryStats(),
            "report": OperationMemoryStats(),
        }
    )

    def __post_init__(self) -> None:
        self.peak_rss_mb = self.startup_rss_mb

    def current_rss_mb(self) -> float:
        rss = _read_rss_mb()
        if rss > self.peak_rss_mb:
            self.peak_rss_mb = rss
        return rss

    def check_memory_budget(self, operation: str = "request") -> float:
        """Verify RSS is safely below MEMORY_SOFT_LIMIT_MB, triggering GC first if needed."""
        settings = get_settings()
        rss = self.current_rss_mb()
        if rss >= settings.MEMORY_SOFT_LIMIT_MB:
            gc.collect()
            rss = self.current_rss_mb()
        if rss >= settings.MEMORY_SOFT_LIMIT_MB:
            logger.warning(
                "Rejecting %s due to memory pressure: current_rss=%.2fMB, soft_limit=%dMB, hard_limit=%dMB",
                operation,
                rss,
                settings.MEMORY_SOFT_LIMIT_MB,
                settings.MEMORY_LIMIT_MB,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Server memory budget threshold reached ({rss:.1f} MB / "
                    f"{settings.MEMORY_LIMIT_MB} MB limit). Please retry shortly."
                ),
            )
        return rss

    @contextmanager
    def track(self, category: str) -> Iterator[None]:
        """Measure memory delta and peak RSS for a named subsystem operation."""
        before = self.current_rss_mb()
        try:
            yield
        finally:
            after = self.current_rss_mb()
            delta = round(after - before, 2)
            stats = self.operations.setdefault(category, OperationMemoryStats())
            stats.last_rss_mb = after
            stats.last_delta_mb = delta
            stats.invocations += 1
            if after > stats.peak_rss_mb:
                stats.peak_rss_mb = after

    def snapshot(self) -> dict[str, object]:
        """Return a serializable diagnostic snapshot of RSS and subsystem metrics."""
        settings = get_settings()
        current = self.current_rss_mb()
        headroom = round(settings.MEMORY_LIMIT_MB - current, 2)
        return {
            "timestamp": datetime.now(UTC).isoformat(),
            "startup_rss_mb": self.startup_rss_mb,
            "current_rss_mb": current,
            "peak_rss_mb": self.peak_rss_mb,
            "memory_limit_mb": settings.MEMORY_LIMIT_MB,
            "memory_soft_limit_mb": settings.MEMORY_SOFT_LIMIT_MB,
            "headroom_mb": headroom,
            "utilization_pct": round((current / settings.MEMORY_LIMIT_MB) * 100, 1),
            "operations": {
                name: {
                    "last_rss_mb": stat.last_rss_mb,
                    "peak_rss_mb": stat.peak_rss_mb,
                    "last_delta_mb": stat.last_delta_mb,
                    "invocations": stat.invocations,
                }
                for name, stat in self.operations.items()
            },
        }


memory_monitor = MemoryMonitor()
