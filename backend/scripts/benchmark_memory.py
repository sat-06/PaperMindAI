"""Real RSS memory benchmark script simulating Render Free 512 MB operation.

Measures:
- Startup RSS (FastAPI + core imports, lazy model NOT loaded yet)
- Quantized ONNX model loading RSS
- Streaming PDF extraction RSS (20-page academic PDF)
- Bounded batch ONNX embedding generation RSS
- FAISS CPU index build & search RSS
- PDF & DOCX report generation RSS
- Sequential and bounded-concurrent execution RSS
"""

from __future__ import annotations

import asyncio
import gc
import io
import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("UPLOAD_DIR", str(BACKEND_DIR / "bench_uploads"))
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{BACKEND_DIR / 'bench_tmp.db'}")
os.environ.setdefault("EMBEDDING_MODEL_DIR", str(BACKEND_DIR / "models" / "all-MiniLM-L6-v2-onnx"))

import faiss
import numpy as np
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.main import app  # noqa: F401
from app.services.embedding_service import embedding_service
from app.services.pdf_service import pdf_service
from app.services.report_service import _build_docx_bytes, _build_pdf_bytes
from app.utils.chunking import chunk_pages
from app.utils.memory_monitor import memory_monitor


def build_20_page_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    para = (
        "Multilingual Indic language modeling benefits from balanced script representation, "
        "careful deduplication, and domain-adapted tokenization across Devanagari and Dravidian scripts. "
    ) * 6
    for i in range(1, 21):
        c.setFont("Helvetica-Bold", 13)
        c.drawString(50, 750, f"Benchmark Academic Paper — Page {i}")
        c.setFont("Helvetica", 10)
        y = 720
        for line_idx in range(18):
            c.drawString(50, y, f"[P{i}.L{line_idx+1}] {para[:85]}")
            y -= 16
        c.showPage()
    c.save()


async def run_benchmarks() -> dict:
    results: dict[str, object] = {}
    results["startup_rss_mb"] = memory_monitor.startup_rss_mb

    pdf_path = BACKEND_DIR / "bench_sample.pdf"
    build_20_page_pdf(pdf_path)

    try:
        # 1. PDF Extraction
        extraction = await pdf_service.extract_text(pdf_path)
        chunks = chunk_pages(extraction.pages)
        results["after_pdf_extraction_rss_mb"] = memory_monitor.current_rss_mb()
        results["pdf_pages"] = extraction.page_count
        results["chunks_created"] = len(chunks)

        # 2. Lazy ONNX Model Load + Bounded Embedding Inference
        texts = [c.content for c in chunks]
        vectors = await embedding_service.embed_texts(texts)
        results["after_onnx_load_and_embed_rss_mb"] = memory_monitor.current_rss_mb()
        results["embedding_shape"] = list(vectors.shape)

        # 3. FAISS CPU Index Build & Search
        with memory_monitor.track("faiss"):
            index = faiss.IndexFlatIP(384)
            index.add(vectors)
            q = await embedding_service.embed_query("Devanagari script tokenization")
            scores, ids = index.search(q.reshape(1, -1).astype(np.float32), 5)
            assert ids.shape == (1, 5)
        results["after_faiss_build_and_search_rss_mb"] = memory_monitor.current_rss_mb()

        # 4. Report Generation (PDF + DOCX)
        sections = [
            ("Executive Summary", ["Benchmark synthesis paragraph." * 10]),
            ("Findings", ["Finding 1", "Finding 2", "Finding 3"]),
        ]
        with memory_monitor.track("report"):
            pdf_bytes = _build_pdf_bytes("Benchmark Report", sections)
            docx_bytes = _build_docx_bytes("Benchmark Report", sections)
            assert len(pdf_bytes) > 500 and len(docx_bytes) > 500
        results["after_report_generation_rss_mb"] = memory_monitor.current_rss_mb()

        # 5. Sequential Embedding Requests (5 iterations)
        for _ in range(5):
            await embedding_service.embed_query("Indic language evaluation benchmark")
        gc.collect()
        results["after_5_sequential_queries_rss_mb"] = memory_monitor.current_rss_mb()

        # 6. Bounded Concurrent Requests (4 tasks)
        await asyncio.gather(
            embedding_service.embed_query("Question 1 on Tamil OCR"),
            embedding_service.embed_query("Question 2 on Hindi NMT"),
            embedding_service.embed_query("Question 3 on Bengali summarization"),
            embedding_service.embed_query("Question 4 on Telugu speech"),
        )
        gc.collect()
        results["after_4_concurrent_queries_rss_mb"] = memory_monitor.current_rss_mb()
        results["peak_rss_mb"] = memory_monitor.peak_rss_mb
        results["snapshot"] = memory_monitor.snapshot()
        return results
    finally:
        pdf_path.unlink(missing_ok=True)
        (BACKEND_DIR / "bench_tmp.db").unlink(missing_ok=True)


if __name__ == "__main__":
    report = asyncio.run(run_benchmarks())
    print(json.dumps(report, indent=2))
