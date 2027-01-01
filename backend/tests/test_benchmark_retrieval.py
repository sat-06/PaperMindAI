"""Exercise the offline benchmark without downloading weights or calling a provider."""

import json

import pytest

from scripts import benchmark_retrieval as bench


def test_partial_evidence_maps_to_first_source_even_with_duplicates():
    assert bench.score(["a", "b"], ["unrelated", "b", "b"]) == {
        "recall": 0.5,
        "reciprocal_rank": 0.5,
        "evidence_precision": 0.5,
        "complete_evidence": False,
        "evidence_sources": {"a": None, "b": 2},
    }


def test_complete_evidence_can_include_distractors():
    result = bench.score(["a", "b"], ["b", "unrelated", "a"])
    assert result["complete_evidence"] is True
    assert result["evidence_sources"] == {"a": 3, "b": 1}
    assert result["evidence_precision"] == pytest.approx(2 / 3)
    assert result["recall"] == result["reciprocal_rank"] == 1


@pytest.mark.parametrize("ranked", [[], ["unrelated"]])
def test_missing_evidence_has_no_source_number(ranked):
    result = bench.score(["a"], ranked)
    assert result["complete_evidence"] is False
    assert result["evidence_sources"] == {"a": None}
    assert result["evidence_precision"] == result["recall"] == result["reciprocal_rank"] == 0


@pytest.mark.asyncio
async def test_benchmark_ranks_fixture_evidence_offline(monkeypatch):
    import numpy as np

    fixture = json.loads(bench.FIXTURE.read_text(encoding="utf-8"))
    # Give each page a unique direction. Each query matches its first gold page.
    directions = {
        f"{paper}:{i}": page
        for paper, pages in fixture["papers"].items()
        for i, page in enumerate(pages, 1)
    }
    ids = {page: i for i, page in enumerate(directions.values())}
    for case in fixture["cases"]:
        ids[case["question"]] = ids[directions[case["expected"][0]]]

    def embed(self, texts):
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            vectors[i, ids[text]] = 1
        return vectors

    monkeypatch.setattr(bench.EmbeddingService, "embed_texts_sync", embed)
    report = await bench.benchmark(top_k=1)
    assert report["chunks"] == len(directions)
    assert report["mrr_at_k"] == 1
    assert report["recall_at_k"] == pytest.approx(10 / 11)
    assert report["evidence_precision_at_k"] == 1
    assert report["complete_evidence_at_k"] == pytest.approx(9 / 11)
    for row in report["results"]:
        assert row["retrieved"] == row["expected"][:1]
        assert row["evidence_sources"][row["expected"][0]] == 1
        assert row["complete_evidence"] == (len(row["expected"]) == 1)


@pytest.mark.asyncio
async def test_hybrid_benchmark_uses_the_question_text(monkeypatch):
    import numpy as np

    # With equal embeddings only BM25 can tell the pages apart.
    monkeypatch.setattr(
        bench.EmbeddingService,
        "embed_texts_sync",
        lambda self, texts: np.full((len(texts), 384), 384**-0.5, dtype=np.float32),
    )
    dense = await bench.benchmark(top_k=3)
    hybrid = await bench.benchmark(top_k=3, hybrid=True)
    assert hybrid["recall_at_k"] > dense["recall_at_k"]
