"""Compare paired query variants on the same local English index."""

import argparse
import asyncio
import json
from pathlib import Path
from statistics import mean

from scripts.benchmark_retrieval import benchmark

FIXTURE = Path(__file__).with_name("indic_cases.json")
LANGUAGES = ("hi", "bn")


def make_fixture(rows: dict, translations: dict | None = None) -> dict:
    if translations is not None and (
        not isinstance(translations, dict) or translations.keys() != rows.keys()
    ):
        raise ValueError("Expected one translation pair per passage ID")

    cases = []
    for key, row in rows.items():
        if translations is not None:
            pair = translations[key]
            if not isinstance(pair, dict) or set(pair) != set(LANGUAGES):
                raise ValueError(f"{key}: expected both hi and bn translations")
        for lang in LANGUAGES:
            variants = {"original": row[lang], "reference": row["en"]}
            if translations is not None:
                variants["cached"] = translations[key][lang]
            for variant, text in variants.items():
                if not isinstance(text, str) or not text.strip():
                    raise ValueError(f"{key}: missing {lang} {variant} query")
                cases.append({
                    "language": lang,
                    "variant": variant,
                    "question": text,
                    "expected": [f"{key}:1"],
                })
    return {"papers": {k: [v["passage"]] for k, v in rows.items()}, "cases": cases}


def summarize(results: list[dict]) -> dict:
    """Each question has one target. Keep empty rankings in both denominators."""
    groups = {}
    for row in results:
        group = groups.setdefault(row["language"], {}).setdefault(row["variant"], [])
        group.append(row)

    summary = {}
    for lang, variants in groups.items():
        summary[lang] = {}
        for name, rows in variants.items():
            summary[lang][name] = {
                "queries": len(rows),
                "empty": sum(not r["retrieved"] for r in rows),
                "recall_at_1": mean(r["expected"][0] in r["retrieved"][:1] for r in rows),
                "recall_at_3": mean(r["expected"][0] in r["retrieved"][:3] for r in rows),
            }
    return summary


async def evaluate(translations: dict | None = None) -> dict:
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
    report = await benchmark(3, fixture=make_fixture(rows, translations))
    return {
        "chunks": report["chunks"],
        "by_language": summarize(report["results"]),
        "results": report["results"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", type=Path, help="Cached English outputs by ID and language")
    args = parser.parse_args()
    cache = None
    if args.translations:
        cache = json.loads(args.translations.read_text(encoding="utf-8"))
        if not isinstance(cache, dict):
            parser.error("--translations must contain a JSON object")
    print(json.dumps(asyncio.run(evaluate(cache)), indent=2, ensure_ascii=False))
