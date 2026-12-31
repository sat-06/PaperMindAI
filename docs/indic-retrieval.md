# Hindi and Bengali questions over English passages

From `backend/`, use the existing backend environment and local ONNX assets.
If the weights are missing, provision them once with
`python scripts/download_onnx_model.py` before going offline.

```sh
python -m scripts.benchmark_indic > indic.json
python -m pytest -q tests/test_benchmark_indic.py tests/test_benchmark_retrieval.py
```

## What is measured

[The fixture](../backend/scripts/indic_cases.json) contains twelve original,
synthetic passages in six pairs. Each has a nearby distractor about rice,
solar panels, railways, rivers, reading or forest sensors. Each question
has one gold passage, a Hindi and Bengali version, and one fixed English
reference shared across languages. The examples are AI-assisted and have
not had independent linguistic review.

All variants search the same twelve English chunks. The existing offline
retrieval runner uses local quantized all-MiniLM-L6-v2, an in-memory
SQLite database, FAISS and the 0.05 minimum score. A hit means the gold ID
appears in the first one or three returned chunks. Divide by all twelve
questions in that group, including empty rankings. The JSON includes IDs
and rankings for checking individual misses.

## Local baseline

Python 3.12.16, ONNX Runtime 1.32.0, FAISS CPU 1.16.1.
The two offline runs produced identical JSON.

| Query language | Input to retrieval | Recall@1 | Recall@3 | Empty |
| --- | --- | ---: | ---: | ---: |
| Hindi | Original | 1/12 | 4/12 | 0 |
| Hindi | English reference | 12/12 | 12/12 | 0 |
| Bengali | Original | 1/12 | 1/12 | 0 |
| Bengali | English reference | 12/12 | 12/12 | 0 |

The shared references retrieve every target in this small collection.
This estimates the gap with an aligned English query. It cannot establish
what a translator will produce or predict quality on full papers.
No translation provider ran for this baseline.

## Evaluating a translator separately

To add a `cached` group, supply a local JSON object keyed by every passage
ID. For example, the entry for `rice-water` must have the form
`{"hi": "...", "bn": "..."}`. Use the English outputs translated separately
from each original question. Keep provider, version and settings with your
results. Missing or blank translations are rejected to keep denominators
comparable. Results include query text, so use only public synthetic inputs.

```sh
python -m scripts.benchmark_indic --translations outputs.json
```

Today `TranslationService` accepts `en-IN` as a source but rejects it as a
target before the provider call. For a future live trial, verify provider
support for each direction, then add an opt-in query translation path
with an explicit pair allowlist and a fallback to the original query on
failure. Track those failures separately. Keep the general translation
endpoint and its allowed targets unchanged. Compare real cached outputs
and measure latency and memory before changing the default retrieval path.
