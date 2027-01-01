"""User-isolated hybrid (FAISS and BM25) retrieval with on-demand PostgreSQL recovery."""

from __future__ import annotations

import asyncio
import gc
import logging
import weakref
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.paper import PaperChunk, ResearchPaper
from app.services.lexical_index import BM25Index, reciprocal_rank_fusion
from app.utils.memory_monitor import memory_monitor

if TYPE_CHECKING:
    import faiss
    import numpy as np

logger = logging.getLogger(__name__)

_TEXT_BATCH_SIZE = 200


@dataclass
class UserVectorCacheEntry:
    index: faiss.IndexFlatIP
    chunk_ids: list[str]
    paper_ids: list[str]
    # None when hybrid search is turned off.
    lexical: BM25Index | None = None


class VectorService:
    """Manages on-demand, user-isolated FAISS CPU indexes rebuilt from DB embeddings."""

    def __init__(self) -> None:
        self._cache: OrderedDict[str, UserVectorCacheEntry] = OrderedDict()
        self._locks: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            weakref.WeakKeyDictionary()
        )

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        lock = self._locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[loop] = lock
        return lock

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
                lexical=(
                    await self._build_lexical_index(db, user_id, chunk_ids)
                    if settings.HYBRID_SEARCH_ENABLED
                    else None
                ),
            )

    async def _build_lexical_index(
        self, db: AsyncSession, user_id: str, chunk_ids: list[str]
    ) -> BM25Index:
        """Index the chunk texts in the same order as the FAISS vectors."""
        lexical = BM25Index()
        for i in range(0, len(chunk_ids), _TEXT_BATCH_SIZE):
            batch = chunk_ids[i : i + _TEXT_BATCH_SIZE]
            stmt = select(PaperChunk.id, PaperChunk.content).where(
                PaperChunk.user_id == user_id, PaperChunk.id.in_(batch)
            )
            texts = dict((await db.execute(stmt)).tuples().all())
            for cid in batch:
                # A chunk deleted in the meantime still needs its position.
                lexical.add(texts.get(cid, ""))
        lexical.finish()
        return lexical

    async def get_or_load_user_index(
        self, db: AsyncSession, user_id: str
    ) -> UserVectorCacheEntry:
        """Return cached FAISS index for user_id or rebuild it on demand."""
        settings = get_settings()
        async with self._get_lock():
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
        async with self._get_lock():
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
        query_text: str | None = None,
    ) -> list[tuple[str, float]]:
        """Search a user's chunks and return [(chunk_id, cosine_score), ...].

        With query_text, the FAISS and BM25 rankings are combined with Reciprocal Rank
        Fusion. This changes which chunks are returned and their order, but the scores
        are still cosine similarities and min_score still applies to all of them.
        Without it, or with HYBRID_SEARCH_ENABLED=false, only FAISS is used.
        """
        settings = get_settings()
        entry = await self.get_or_load_user_index(db, user_id)
        if entry.index.ntotal == 0:
            return []

        allowed_papers = set(paper_ids) if paper_ids else None
        hybrid = bool(query_text and entry.lexical)
        limit = max(top_k, settings.HYBRID_CANDIDATES) if hybrid else top_k
        hits = self._rank_dense(entry, query_vector, limit, allowed_papers, min_score)
        if hybrid:
            cosines = dict(hits)
            dense = list(cosines)
            lexical = self._rank_lexical(entry, query_text, limit, allowed_papers)
            for idx in lexical:
                if idx not in cosines:
                    cosines[idx] = float(entry.index.reconstruct(idx) @ query_vector.reshape(-1))
            fused = reciprocal_rank_fusion([dense, lexical], settings.HYBRID_RRF_K)
            hits = [(idx, cosines[idx]) for idx in fused if cosines[idx] >= min_score]

        return [(entry.chunk_ids[idx], round(score, 4)) for idx, score in hits[:top_k]]

    @staticmethod
    def _rank_lexical(
        entry: UserVectorCacheEntry, query_text: str, limit: int, allowed_papers: set[str] | None
    ) -> list[int]:
        """Return the FAISS positions of the best BM25 matches, best first."""
        import numpy as np

        allowed = None
        if allowed_papers:
            allowed = np.fromiter((pid in allowed_papers for pid in entry.paper_ids), dtype=bool)
        return entry.lexical.rank(query_text, limit, allowed)

    @staticmethod
    def _rank_dense(
        entry: UserVectorCacheEntry,
        query_vector: np.ndarray,
        limit: int,
        allowed_papers: set[str] | None,
        min_score: float,
    ) -> list[tuple[int, float]]:
        """Return [(FAISS position, cosine_score), ...], best first."""
        import numpy as np

        # When filtering by paper_ids, scan enough candidates to avoid missing matching papers
        if allowed_papers:
            candidate_k = (
                entry.index.ntotal
                if entry.index.ntotal <= 5000
                else min(entry.index.ntotal, max(limit * 20, 200))
            )
        else:
            candidate_k = min(entry.index.ntotal, limit)

        q = query_vector.reshape(1, -1).astype(np.float32)
        with memory_monitor.track("faiss"):
            scores, indices = entry.index.search(q, candidate_k)

        hits: list[tuple[int, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < 0 or idx >= len(entry.chunk_ids):
                continue
            if float(score) < min_score:
                continue
            pid = entry.paper_ids[idx]
            if allowed_papers is not None and pid not in allowed_papers:
                continue
            hits.append((int(idx), float(score)))
            if len(hits) >= limit:
                break

        return hits


vector_service = VectorService()
