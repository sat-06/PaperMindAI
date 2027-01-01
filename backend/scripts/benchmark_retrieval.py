"""Run with python -m scripts.benchmark_retrieval from backend/."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from statistics import mean

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.database import Base
from app.models import PaperChunk, ResearchPaper, User
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService
from app.utils.chunking import chunk_pages

FIXTURE = Path(__file__).with_name("retrieval_cases.json")
USER_ID = "benchmark"


def score(expected: list[str], ranked: list[str]) -> dict:
    """Map each required page to its first one-based [Source N] in the RAG context."""
    if not expected:
        raise ValueError("Each question needs at least one expected chunk")
    positions = {}
    for index, key in enumerate(ranked, 1):
        positions.setdefault(key, index)
    sources = {key: positions.get(key) for key in expected}
    hits = [index for index in sources.values() if index is not None]
    return {
        "recall": len(hits) / len(sources),
        "reciprocal_rank": 1 / min(hits) if hits else 0.0,
        "evidence_precision": len(hits) / len(positions) if positions else 0.0,
        "complete_evidence": len(hits) == len(sources),
        "evidence_sources": sources,
    }


async def index_papers(
    db: AsyncSession, papers: dict[str, list[str]], model: EmbeddingService
) -> set[str]:
    db.add(User(id=USER_ID, email="benchmark@example.org", full_name="Fixture", password_hash=""))
    chunk_ids = set()
    for paper_id, pages in papers.items():
        chunks = chunk_pages(list(enumerate(pages, 1)))
        if [c.page_number for c in chunks] != list(range(1, len(pages) + 1)):
            raise ValueError(f"{paper_id}: each fixture page must yield exactly one chunk")
        paper = ResearchPaper(
            id=paper_id,
            user_id=USER_ID,
            title=paper_id,
            status="completed",
            original_filename=f"{paper_id}.pdf",
            storage_key=paper_id,
            file_size_bytes=0,
            page_count=len(pages),
            chunk_count=len(chunks),
        )
        # Use the local ONNX path even if the app is configured for a remote provider.
        vectors = model.embed_texts_sync([chunk.content for chunk in chunks])
        for chunk, vector in zip(chunks, vectors, strict=True):
            key = f"{paper_id}:{chunk.page_number}"
            chunk_ids.add(key)
            paper.chunks.append(
                PaperChunk(
                    id=key,
                    user_id=USER_ID,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    embedding_bytes=vector.tobytes(),
                )
            )
        db.add(paper)
    await db.flush()
    return chunk_ids


async def benchmark(top_k: int, hybrid: bool = False) -> dict:
    """Measure FAISS alone, or FAISS combined with BM25 if hybrid is true."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    model = EmbeddingService()
    search = VectorService()
    results = []
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with AsyncSession(engine) as db:
            chunk_ids = await index_papers(db, fixture["papers"], model)
            for case in fixture["cases"]:
                unknown = set(case["expected"]) - chunk_ids
                if unknown:
                    raise ValueError(f"Unknown evidence IDs: {sorted(unknown)}")
                query = model.embed_texts_sync([case["question"]])[0]
                hits = await search.search_user_chunks(
                    db,
                    USER_ID,
                    query,
                    top_k=top_k,
                    min_score=0.05,
                    query_text=case["question"] if hybrid else None,
                )
                ranked = [key for key, _ in hits]
                results.append({**case, "retrieved": ranked, **score(case["expected"], ranked)})
    finally:
        await engine.dispose()

    return {
        "top_k": top_k,
        "chunks": len(chunk_ids),
        "recall_at_k": mean(r["recall"] for r in results),
        "mrr_at_k": mean(r["reciprocal_rank"] for r in results),
        "evidence_precision_at_k": mean(r["evidence_precision"] for r in results),
        "complete_evidence_at_k": mean(r["complete_evidence"] for r in results),
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate offline retrieval on synthetic papers.")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be positive")
    reports = {
        "dense": asyncio.run(benchmark(args.top_k)),
        "hybrid": asyncio.run(benchmark(args.top_k, hybrid=True)),
    }
    print(json.dumps(reports, indent=2))
