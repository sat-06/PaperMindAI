"""Exercise the offline benchmark without downloading weights or calling a provider."""

import json

import pytest

from scripts import benchmark_retrieval as bench


def test_partial_recall_and_first_relevant_rank():
    assert bench.score(["a", "b"], ["unrelated", "b", "b"]) == {
        "recall": 0.5,
        "reciprocal_rank": 0.5,
    }
    assert bench.score(["a"], []) == {"recall": 0, "reciprocal_rank": 0}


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
    assert report["recall_at_k"] == 0.875
    for row in report["results"]:
        assert row["retrieved"] == row["expected"][:1]
