"""BM25, rank fusion and hybrid search, without the embedding model."""

from __future__ import annotations

from unittest.mock import AsyncMock

import numpy as np
import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import Settings, get_settings
from app.core.database import Base
from app.models.paper import PaperChunk, ResearchPaper
from app.models.user import User
from app.routes.search import semantic_search
from app.schemas.analysis import SemanticSearchRequest
from app.services.embedding_service import embedding_service
from app.services.lexical_index import BM25Index, reciprocal_rank_fusion, tokenize
from app.services.rag_service import RagService
from app.services.vector_service import VectorService, vector_service


def bm25(*texts):
    index = BM25Index()
    for text in texts:
        index.add(text)
    index.finish()
    return index


@pytest.mark.parametrize(
    ("text", "tokens"),
    [
        ("What is the BLEU of GPT-4?", ["bleu", "gpt", "4", "gpt4"]),
        ("snake_case", ["snake", "case", "snakecase"]),
        ("ef\ufb01cient", ["efficient"]),  # PDFs often contain the fi ligature
        ("हिन्दी भाषा।", ["हिन्दी", "भाषा"]),
        ("the of - ?", []),
    ],
)
def test_tokenize(text, tokens):
    assert tokenize(text) == tokens


def test_bm25_matches_hand_computed_weights():
    index = bm25("alpha beta", "alpha alpha gamma delta", "beta")
    ranking = index.rank("alpha", 10)
    # df=2 of 3 texts, mean length 7/3. Text 1: tf=2, length 4. Text 0: tf=1, length 2.
    idf = np.log(1 + 1.5 / 2.5)
    expected = {
        0: idf * 2.2 / (1 + 1.2 * (0.25 + 0.75 * 2 / (7 / 3))),
        1: idf * 2 * 2.2 / (2 + 1.2 * (0.25 + 0.75 * 4 / (7 / 3))),
    }
    start, end = index._offsets[index._vocabulary["alpha"]:][:2]
    weights = dict(zip(index._posting_positions[start:end], index._posting_weights[start:end]))
    assert weights == pytest.approx(expected)
    assert ranking == sorted(expected, key=expected.get, reverse=True)


def test_bm25_prefers_rare_terms_and_skips_texts_without_a_match():
    index = bm25("model results", "model model model", "model XR-71", "unrelated")
    assert index.rank("model XR71", 10)[0] == 2
    assert index.rank("XR-71", 10) == [2]
    assert index.rank("what is the", 10) == index.rank("missing", 10) == []


def test_bm25_limit_filter_and_ties():
    index = bm25("same text", "same text", "same text")
    assert index.rank("text", 2) == [0, 1]
    assert index.rank("text", 2, np.array([False, True, True])) == [1, 2]


@pytest.mark.parametrize("index", [bm25(), bm25(""), bm25("the", "")])
def test_bm25_without_terms(index):
    assert index.rank("anything", 5) == []


def test_rrf_adds_reciprocal_ranks_and_breaks_ties_by_first_ranking():
    # 7: 1/61 + 1/63, 5: 1/62 + 1/62, 9 and 3: 1/63 and 1/61
    assert reciprocal_rank_fusion([[7, 5, 9], [3, 5, 7]], k=60) == [7, 5, 3, 9]
    assert reciprocal_rank_fusion([[1], [2]], k=60) == [1, 2]
    assert reciprocal_rank_fusion([[2], [1]], k=60) == [2, 1]
    assert reciprocal_rank_fusion([[], []], k=60) == []


def test_rrf_constant_decides_between_one_top_rank_and_two_lower_ones():
    rankings = [[1, 8, 2], [9, 7, 2]]
    assert reciprocal_rank_fusion(rankings, k=1)[0] == 1
    assert reciprocal_rank_fusion(rankings, k=60)[0] == 2


@pytest.mark.parametrize(
    "value", [{"HYBRID_RRF_K": 0}, {"HYBRID_RRF_K": 1001}, {"HYBRID_CANDIDATES": 9}, {"HYBRID_CANDIDATES": 201}]
)
def test_settings_are_bounded(value):
    with pytest.raises(ValidationError):
        Settings(**value)


# Passages as (paper, text, 3-d embedding). Questions are embedded as QUERY.
QUERY = np.array([1, 0, 0], dtype=np.float32)
PASSAGES = [
    ("a", "Passengers waited less after the change.", (0.9, 0.1, 0)),
    ("a", "Travellers spent less time at stops.", (0.8, 0.2, 0)),
    ("a", "Delays were recorded with the TRX-9 logger.", (0.3, 0.9, 0)),
    ("b", "A TRX-9 logger was also used in spring.", (0.2, 0.9, 0)),
]


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        for user in ("alice", "bob", "empty"):
            session.add(
                User(id=user, email=f"{user}@example.test", full_name=user, password_hash="test")
            )
        for paper, owner in (("a", "alice"), ("b", "alice"), ("c", "bob")):
            session.add(
                ResearchPaper(
                    id=paper,
                    user_id=owner,
                    title=paper,
                    original_filename="p.pdf",
                    storage_key=paper,
                    file_size_bytes=1,
                    status="completed",
                )
            )
        await session.flush()
        passages = [*PASSAGES, ("c", "Bob also has a TRX-9 logger.", (1, 0, 0))]
        for i, (paper, text, embedding) in enumerate(passages):
            session.add(
                PaperChunk(
                    id=str(i),
                    user_id="bob" if paper == "c" else "alice",
                    paper_id=paper,
                    chunk_index=i,
                    page_number=1,
                    content=text,
                    embedding_bytes=np.array(embedding, dtype=np.float32).tobytes(),
                )
            )
        await session.commit()
        yield session
    await engine.dispose()


@pytest.fixture
def search(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "EMBEDDING_DIM", 3)
    monkeypatch.setattr(get_settings(), "MEMORY_SOFT_LIMIT_MB", 8192)
    service = VectorService()

    async def run(text, user="alice", **kwargs):
        return await service.search_user_chunks(db, user, QUERY, query_text=text, **kwargs)

    return run


@pytest.mark.asyncio
async def test_exact_term_is_found_and_keeps_its_cosine_score(search):
    assert [cid for cid, _ in await search(None, top_k=2)] == ["0", "1"]
    hits = dict(await search("Which TRX-9 logger?", top_k=2))
    assert hits == {"2": 0.3, "3": 0.2}


@pytest.mark.asyncio
async def test_lexical_hit_outside_the_dense_candidates_is_scored(search, monkeypatch):
    monkeypatch.setattr(get_settings(), "HYBRID_CANDIDATES", 1)
    assert await search("spring", top_k=2) == [("0", 0.9), ("3", 0.2)]


@pytest.mark.asyncio
@pytest.mark.parametrize("question", [None, "", "How long do people queue?"])
async def test_question_without_shared_terms_uses_the_dense_order(search, question):
    assert await search(question, top_k=4) == [("0", 0.9), ("1", 0.8), ("2", 0.3), ("3", 0.2)]


@pytest.mark.asyncio
async def test_min_score_also_applies_to_lexical_hits(search):
    assert [cid for cid, _ in await search("TRX-9", min_score=0.25)] == ["2", "0", "1"]


@pytest.mark.asyncio
async def test_user_and_paper_filters_apply_to_both_rankings(search):
    assert {cid for cid, _ in await search("TRX-9")} == {"0", "1", "2", "3"}
    assert [cid for cid, _ in await search("TRX-9", user="bob")] == ["4"]
    assert [cid for cid, _ in await search("TRX-9", paper_ids=["b"])] == ["3"]
    assert await search("TRX-9", paper_ids=["c"]) == []


@pytest.mark.asyncio
async def test_empty_index(search):
    assert await search("TRX-9", user="empty") == []


@pytest.mark.asyncio
async def test_hybrid_search_can_be_turned_off(search, monkeypatch):
    monkeypatch.setattr(get_settings(), "HYBRID_SEARCH_ENABLED", False)
    assert await search("TRX-9", top_k=2) == [("0", 0.9), ("1", 0.8)]


@pytest.mark.asyncio
async def test_search_and_chat_pass_the_question_to_bm25(db, monkeypatch):
    find = AsyncMock(return_value=[])
    monkeypatch.setattr(vector_service, "search_user_chunks", find)
    monkeypatch.setattr(embedding_service, "embed_query", AsyncMock(return_value=QUERY))
    alice = await db.get(User, "alice")

    await semantic_search(SemanticSearchRequest(query="TRX-9"), current_user=alice, db=db)
    assert find.await_args.kwargs["query_text"] == "TRX-9"

    rag = RagService()
    conversation = await rag.create_conversation(db, alice, "Loggers", [])
    await rag.ask_question(db, alice, conversation.id, " Which TRX-9 logger? ")
    assert find.await_args.kwargs["query_text"] == "Which TRX-9 logger?"
