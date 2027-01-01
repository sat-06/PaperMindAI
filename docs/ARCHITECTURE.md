# PaperMindAI System Architecture

This document explains how PaperMindAI is structured across the frontend, backend API, asynchronous ingestion pipeline, vector search, and external AI integrations.

---

## 1. High-Level Overview

PaperMindAI is a decoupled full-stack application designed to operate reliably within free/low-cost hosting constraints (Vercel for the static React SPA and Render Free 512 MB RAM for the FastAPI API).

```mermaid
flowchart TD
    User["Researcher Browser"] --> FE["React + TypeScript + Vite SPA"]
    FE -->|"Demo Mode (Offline)"| Demo["Bundled Sample Corpus (demoData.ts)"]
    FE -->|"Live Mode (REST + JWT + X-Visitor-Id)"| API["FastAPI Backend (app/main.py)"]

    API --> Auth["Auth & Visitor Isolation (auth_service.py)"]
    API --> Ingestion["Background PDF & OCR Pipeline (paper_service.py)"]
    API --> RAG["Grounded RAG Chat (rag_service.py)"]
    API --> Analysis["Summary / Comparison / Gap Services"]
    API --> Media["Translation, Bulbul TTS & PDF/DOCX Reports"]

    Ingestion -->|"Digital PDFs"| PyPDF["pypdf Streaming Extractor"]
    Ingestion -->|"Scanned PDFs"| DocAI["Sarvam Document AI (/doc-ai/v1)"]
    PyPDF --> Chunk["Paragraph-Aware Chunker (chunking.py)"]
    DocAI --> Chunk
    Chunk --> ONNX["Quantized all-MiniLM-L6-v2 ONNX (384-d)"]
    ONNX --> DB[("SQLAlchemy Async DB (SQLite dev / PostgreSQL prod)")]
    DB -->|"On-demand per-user rebuild"| FAISS["FAISS CPU IndexFlatIP LRU Cache"]
    FAISS --> RAG
    RAG --> SarvamLLM["Sarvam Chat (sarvam-105b)"]
```

---

## 2. Backend Module Layout

```text
backend/
├── alembic/                 # Async Alembic migrations (0001_initial_schema.py)
├── app/
│   ├── core/                # Config (pydantic-settings), async SQLAlchemy, logging, rate limit, JWT
│   ├── models/              # ORM models: User, ResearchPaper, PaperChunk, ProcessingJob, Conversation,
│   │                        # Message, Summary, Comparison, ResearchGapAnalysis, GeneratedReport, AudioFile
│   ├── routes/              # FastAPI routers under /api/*
│   ├── schemas/             # Pydantic v2 request/response schemas
│   ├── services/            # Business logic, Sarvam SDK integration, ONNX embeddings, FAISS, storage
│   ├── utils/               # Text chunking, RSS memory monitor, file/language validators
│   └── main.py              # App factory, CORS, exception handler, lifespan startup/shutdown
├── scripts/
│   ├── download_onnx_model.py
│   └── benchmark_memory.py
├── tests/                   # Pytest async integration & unit test suite
├── pyproject.toml           # Ruff & Pytest configuration
└── requirements*.txt        # Runtime and dev dependencies
```

### Key Architectural Patterns

1. **Lazy Heavy Imports (`test_lazy_startup_imports_without_heavy_libs`)**:
   - FastAPI startup avoids importing `numpy`, `onnxruntime`, `tokenizers`, `faiss`, `pypdf`, `reportlab`, `python-docx`, or `sarvamai` so `/api/health/live` boots with minimal RSS.
2. **Memory-Safe Streaming & Bounded Concurrency**:
   - Uploads stream in 256 KB chunks to temp files, check `%PDF-` magic bytes, and enforce `MAX_DOCUMENT_SIZE_MB` (15 MB) and `MAX_PDF_PAGES` (80 pages).
   - `MAX_CONCURRENT_PROCESSING=1` serializes heavy PDF/ONNX/OCR jobs via an `asyncio.Semaphore`.
   - `MemoryMonitor` checks process RSS against `MEMORY_SOFT_LIMIT_MB` (420 MB / 512 MB limit) before heavy operations.
3. **User-Isolated Ephemeral FAISS Recovery**:
   - 384-d float32 embeddings are persisted in `paper_chunks.embedding_bytes`.
   - `VectorService` maintains a bounded LRU cache (`FAISS_CACHE_MAX_USERS=5`) of per-user `faiss.IndexFlatIP` indexes rebuilt from the database whenever needed.
4. **Epistemic Separation in Research Gap Analysis**:
   - `ResearchGapAnalysis` explicitly separates `source_supported_claims` (paper title + page reference) from `ai_suggestions` and `research_opportunities`.

### List Pagination Contract

`GET /api/papers` and `GET /api/reports` keep their existing JSON array response. They accept optional query parameters:

- `limit`: integer from 1 to 100. When omitted, the endpoint returns the full collection, preserving the existing behavior.
- `offset`: integer greater than or equal to 0, defaulting to 0.

Pagination is applied after authenticated `user_id` scoping and, for papers, after the existing `search` and `status` filters. Paper results keep `sort_by`/`sort_dir` ordering and use the paper `id` as a stable final tie-breaker; report results stay newest-first with the report `id` as a stable final tie-breaker. Invalid `limit` or `offset` values return HTTP 422. The TypeScript services in `frontend/src/services` expose the same optional parameters.

---

## 3. Frontend Architecture

```text
frontend/
├── src/
│   ├── components/          # BrandLogo, ProtectedRoute, ErrorBoundary, ui/* (Button, Card, Modal, etc.)
│   ├── context/             # AuthContext (Demo/Live mode + backend wake probe), ToastContext
│   ├── data/                # demoData.ts (offline sample corpus & local search)
│   ├── hooks/               # useAuth, useToast
│   ├── layouts/             # DashboardLayout (responsive sidebar + backend status bar)
│   ├── pages/               # Route-level views (lazy-loaded dashboard pages)
│   ├── services/            # Fetch client with cold-start retry, timeouts, and domain API wrappers
│   ├── types/               # TypeScript interfaces matching backend Pydantic schemas
│   └── utils/               # Formatting helpers
└── tests/                   # Node built-in test runner suites (*.test.mjs)
```

### Dual-Mode UX (Demo vs. Live Visitor Mode)

- **Demo Mode:** Works instantaneously without a running backend using `demoData.ts`.
- **Live Mode:** Automatically provisions an isolated anonymous visitor identity (`visitorId` + `visitorSecret` in `localStorage`) exchanged for a scoped JWT via `POST /api/auth/visitor`. Cold-start probes (`/api/health/ready`) handle sleeping Render Free instances with exponential backoff.

---

## 4. Database Schema

Managed via Alembic ([0001_initial_schema.py](file:///d:/PaperMindAI/backend/alembic/versions/0001_initial_schema.py)):

- `users`: Registered researchers and isolated `visitor-*@visitor.papermind.local` accounts.
- `research_papers` & `paper_chunks`: Uploaded PDFs, metadata, processing status, chunk text, and serialized 384-d float32 vectors.
- `processing_jobs`: Async ingestion/OCR progress tracking and stale-job recovery on startup.
- `conversations` & `messages`: Grounded Q&A sessions with citations (`paper_id`, `page_number`, `chunk_id`, `score`) and follow-up questions.
- `summaries`, `comparisons`, `research_gap_analyses`: Structured AI outputs.
- `generated_reports` & `audio_files`: Persisted PDF/DOCX reports and WAV audio briefings.
