"""Offline regressions for the paired Indic retrieval evaluation."""

import json

import pytest

from scripts import benchmark_indic as indic

ROW = {"x": {"passage": "A passage", "hi": "कब?", "bn": "কখন?", "en": "When?"}}


def test_fixture_aligns_targets_and_separates_real_outputs():
    fixture = indic.make_fixture(ROW, {"x": {"hi": "What time?", "bn": "At what time?"}})
    assert fixture["papers"] == {"x": ["A passage"]}
    assert all(case["expected"] == ["x:1"] for case in fixture["cases"])
    assert {(c["language"], c["variant"]): c["question"] for c in fixture["cases"]} == {
        ("hi", "original"): "कब?",
        ("hi", "reference"): "When?",
        ("hi", "cached"): "What time?",
        ("bn", "original"): "কখন?",
        ("bn", "reference"): "When?",
        ("bn", "cached"): "At what time?",
    }


@pytest.mark.parametrize("cache", [{}, {"x": {"hi": "When?"}}, {"x": {"hi": " ", "bn": "When?"}}])
def test_incomplete_translation_cache_is_rejected(cache):
    with pytest.raises(ValueError):
        indic.make_fixture(ROW, cache)


def test_misses_stay_in_the_denominator_and_ranks_are_separate():
    results = [
        {"language": "bn", "variant": "original", "expected": ["a"], "retrieved": ranked}
        for ranked in ([], ["a"], ["b", "c", "a"], ["b", "c", "d"])
    ]
    assert indic.summarize(results)["bn"]["original"] == {
        "queries": 4, "empty": 1, "recall_at_1": 0.25, "recall_at_3": 0.5
    }


@pytest.mark.asyncio
async def test_default_run_uses_local_retrieval_and_no_cached_outputs(monkeypatch):
    import numpy as np

    from scripts.benchmark_retrieval import EmbeddingService

    rows = json.loads(indic.FIXTURE.read_text(encoding="utf-8"))
    ids = {row[k]: i for i, row in enumerate(rows.values()) for k in ("passage", "hi", "bn", "en")}

    def embed(self, texts):
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            vectors[i, ids[text]] = 1
        return vectors

    monkeypatch.setattr(EmbeddingService, "embed_texts_sync", embed)
    report = await indic.evaluate()
    assert report["chunks"] == len(rows)
    assert set(report["by_language"]) == {"hi", "bn"}
    for variants in report["by_language"].values():
        assert set(variants) == {"original", "reference"}
        for metrics in variants.values():
            assert metrics["queries"] == len(rows)
            assert metrics["recall_at_1"] == metrics["recall_at_3"] == 1
