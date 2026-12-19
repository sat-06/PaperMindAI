"""User-isolated FAISS CPU vector retrieval with on-demand PostgreSQL recovery."""

from __future__ import annotations

import asyncio
import gc
import logging
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.paper import PaperChunk, ResearchPaper
from app.utils.memory_monitor import memory_monitor

if TYPE_CHECKING:
    import faiss
    import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class UserVectorCacheEntry:
    index: faiss.IndexFlatIP
    chunk_ids: list[str]
    paper_ids: list[str]


class VectorService:
    """Manages on-demand, user-isolated FAISS CPU indexes rebuilt from DB embeddings."""

    def __init__(self) -> None:
        self._cache: OrderedDict[str, UserVectorCacheEntry] = OrderedDict()
        self._lock = asyncio.Lock()

    async def _build_user_index(
        self, db: AsyncSession, user_id: str
    ) -> UserVectorCacheEntry:
        """Rebuild a user's FAISS IndexFlatIP from persisted PaperChunk embeddings."""
        import faiss
        import numpy as np

        settings = get_settings()
        dim = settings.EMBEDDING_DIM

        with memory_monitor.track("faiss"):
            stmt = (
                select(PaperChunk.id, PaperChunk.paper_id, PaperChunk.embedding_bytes)
                .join(ResearchPaper, ResearchPaper.id == PaperChunk.paper_id)
                .where(
                    PaperChunk.user_id == user_id,
                    ResearchPaper.status == "completed",
                    PaperChunk.embedding_bytes.is_not(None),
                )
                .order_by(PaperChunk.created_at, PaperChunk.chunk_index)
            )
            rows = (await db.execute(stmt)).all()

            index = faiss.IndexFlatIP(dim)
            chunk_ids: list[str] = []
            paper_ids: list[str] = []

            batch_size = settings.VECTOR_ADD_BATCH_SIZE
            for i in range(0, len(rows), batch_size):
                batch_rows = rows[i : i + batch_size]
                vecs: list[np.ndarray] = []
                for cid, pid, emb_bytes in batch_rows:
                    if not emb_bytes:
                        continue
                    arr = np.frombuffer(emb_bytes, dtype=np.float32)
                    if arr.shape[0] != dim:
                        continue
                    vecs.append(arr)
                    chunk_ids.append(cid)
                    paper_ids.append(pid)

                if vecs:
                    matrix = np.vstack(vecs).astype(np.float32)
                    index.add(matrix)
                    del matrix
                del vecs

            del rows
            gc.collect()

            return UserVectorCacheEntry(
                index=index,
                chunk_ids=chunk_ids,
                paper_ids=paper_ids,
            )

    async def get_or_load_user_index(
        self, db: AsyncSession, user_id: str
    ) -> UserVectorCacheEntry:
        """Return cached FAISS index for user_id or rebuild it on demand."""
        settings = get_settings()
        async with self._lock:
            entry = self._cache.get(user_id)
            if entry is not None:
                self._cache.move_to_end(user_id)
                return entry

            memory_monitor.check_memory_budget("faiss_index_load")
            entry = await self._build_user_index(db, user_id)
            self._cache[user_id] = entry
            self._cache.move_to_end(user_id)

            while len(self._cache) > settings.FAISS_CACHE_MAX_USERS:
                evicted_user, _ = self._cache.popitem(last=False)
                logger.debug("Evicted FAISS cache for user %s", evicted_user)
                gc.collect()

            return entry

    async def invalidate_user_index(self, user_id: str) -> None:
        """Drop cached FAISS index for a user so next search rebuilds cleanly."""
        async with self._lock:
            if user_id in self._cache:
                del self._cache[user_id]
                gc.collect()

    async def rebuild_user_index(self, db: AsyncSession, user_id: str) -> int:
        """Explicitly rebuild and cache the user's FAISS index, returning vector count."""
        await self.invalidate_user_index(user_id)
        entry = await self.get_or_load_user_index(db, user_id)
        return entry.index.ntotal

    async def search_user_chunks(
        self,
        db: AsyncSession,
        user_id: str,
        query_vector: np.ndarray,
        top_k: int = 8,
        paper_ids: list[str] | None = None,
        min_score: float = 0.0,
    ) -> list[tuple[str, float]]:
        """Search a user's FAISS index and return [(chunk_id, cosine_score), ...]."""
        import numpy as np

        entry = await self.get_or_load_user_index(db, user_id)
        if entry.index.ntotal == 0:
            return []

        allowed_papers = set(paper_ids) if paper_ids else None
        # Fetch wider candidate pool if filtering by paper_ids
        candidate_k = min(
            entry.index.ntotal,
            max(top_k * 5, 40) if allowed_papers else top_k,
        )

        q = query_vector.reshape(1, -1).astype(np.float32)
        with memory_monitor.track("faiss"):
            scores, indices = entry.index.search(q, candidate_k)

        hits: list[tuple[str, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < 0 or idx >= len(entry.chunk_ids):
                continue
            if float(score) < min_score:
                continue
            pid = entry.paper_ids[idx]
            if allowed_papers is not None and pid not in allowed_papers:
                continue
            hits.append((entry.chunk_ids[idx], round(float(score), 4)))
            if len(hits) >= top_k:
                break

        return hits


vector_service = VectorService()
