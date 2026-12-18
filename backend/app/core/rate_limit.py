"""Lightweight in-memory rate limiting and bounded concurrency primitives."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Bounded in-memory per-key sliding-window rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        async with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait before retrying.",
                )
            q.append(now)
            # Evict stale keys periodically to bound memory
            if len(self._hits) > 2000:
                stale = [k for k, vals in self._hits.items() if not vals or vals[-1] < cutoff]
                for k in stale:
                    del self._hits[k]


_limiter: SlidingWindowRateLimiter | None = None
_processing_semaphore: asyncio.Semaphore | None = None


def get_rate_limiter() -> SlidingWindowRateLimiter:
    global _limiter
    if _limiter is None:
        settings = get_settings()
        _limiter = SlidingWindowRateLimiter(
            max_requests=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
            window_seconds=60,
        )
    return _limiter


def get_processing_semaphore() -> asyncio.Semaphore:
    """Return the global bounded concurrency semaphore for heavy document tasks."""
    global _processing_semaphore
    if _processing_semaphore is None:
        settings = get_settings()
        _processing_semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_PROCESSING)
    return _processing_semaphore


async def enforce_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing per-client IP rate limiting."""
    client_host = request.client.host if request.client else "unknown"
    await get_rate_limiter().check(client_host)
