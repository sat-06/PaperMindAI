"""Passage search routes backed by hybrid FAISS and BM25 retrieval."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.paper import PaperChunk, ResearchPaper
from app.models.user import User
from app.schemas.analysis import SearchHit, SemanticSearchRequest, SemanticSearchResponse
from app.services.embedding_service import embedding_service
from app.services.vector_service import vector_service

router = APIRouter(prefix="/api/search", tags=["Semantic Search"])


@router.post(
    "",
    response_model=SemanticSearchResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def semantic_search(
    payload: SemanticSearchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query_vec = await embedding_service.embed_query(payload.query)
    raw_hits = await vector_service.search_user_chunks(
        db=db,
        user_id=current_user.id,
        query_vector=query_vec,
        top_k=payload.top_k,
        paper_ids=payload.paper_ids,
        min_score=payload.min_score,
        query_text=payload.query,
    )
    if not raw_hits:
        return SemanticSearchResponse(query=payload.query, total_hits=0, hits=[])

    chunk_ids = [cid for cid, _ in raw_hits]
    score_map = dict(raw_hits)
    rows = (
        await db.execute(
            select(PaperChunk, ResearchPaper.title, ResearchPaper.tags)
            .join(ResearchPaper, ResearchPaper.id == PaperChunk.paper_id)
            .where(PaperChunk.id.in_(chunk_ids), PaperChunk.user_id == current_user.id)
        )
    ).all()
    lookup = {chunk.id: (chunk, title, tags) for chunk, title, tags in rows}

    hits: list[SearchHit] = []
    for cid in chunk_ids:
        if cid not in lookup:
            continue
        chunk, title, tags = lookup[cid]
        hits.append(
            SearchHit(
                chunk_id=chunk.id,
                paper_id=chunk.paper_id,
                paper_title=title,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=score_map[cid],
                tags=tags or [],
            )
        )

    return SemanticSearchResponse(query=payload.query, total_hits=len(hits), hits=hits)


@router.post("/rebuild-index", dependencies=[Depends(enforce_rate_limit)])
async def rebuild_user_index(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = await vector_service.rebuild_user_index(db, current_user.id)
    return {"status": "rebuilt", "indexed_chunks": total}
