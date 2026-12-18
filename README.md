# IndicResearchMind

**IndicResearchMind** is a greenfield, full-stack AI academic research workspace built specifically for low-memory cloud deployment (**512 MB RAM budget on Render Free**). It unifies digital & scanned PDF ingestion, Sarvam Document AI OCR, quantized ONNX embeddings, user-isolated FAISS vector search, citation-grounded RAG Q&A, structured summarization, multi-paper comparison, research gap analysis, Indic language translation, spoken audio summaries, and PDF/DOCX report export.

---

## Architecture Overview

```text
┌───────────────────────────┐        HTTPS / JWT        ┌────────────────────────────────────┐
│  React + TypeScript       │ ────────────────────────► │  FastAPI (1 Uvicorn Worker)        │
│  Vite + Tailwind +        │                           │  Bounded Concurrency & Rate Limit  │
│  Recharts (Vercel)        │ ◄──────────────────────── │  Memory Monitor (512 MB Guardrail) │
└───────────────────────────┘                           └──────────┬─────────────┬───────────┘
                                                                   │             │
                      ┌────────────────────────────────────────────┘             └────────────────────┐
                      ▼                                                                               ▼
      ┌──────────────────────────────┐                                                ┌──────────────────────────────┐
      │  Local Lean Compute & Disk   │                                                │  External Managed Services   │
      │  • pypdf (streaming, pagewise│                                                │  • PostgreSQL (SQLAlchemy +  │
      │  • Local UPLOAD_DIR Storage  │                                                │    Alembic + chunk vectors)  │
      │    (PDFs, Audio, Reports)    │                                                │  • Sarvam AI SDK             │
      │  • Quantized ONNX MiniLM-L6  │                                                │    (Chat, Doc AI OCR,        │
      │    (384-d, no PyTorch)       │                                                │     Translate, Bulbul TTS)   │
      │  • Per-user FAISS CPU LRU    │                                                └──────────────────────────────┘
      │    rebuilt on demand from DB │
      │  • ReportLab + python-docx   │
      └──────────────────────────────┘
```

### Key Low-Memory Engineering Decisions

1. **Zero Heavy ML Frameworks in Production**: `requirements.txt` contains **no** `torch`, `transformers`, `sentence-transformers`, `opencv`, `pytesseract`, or `easyocr`.
2. **Quantized ONNX Inference**: Uses `Xenova/all-MiniLM-L6-v2` (`model_quantized.onnx`, ~21.9 MB) with `onnxruntime` (`intra_op_num_threads=1`, `inter_op_num_threads=1`, `enable_mem_pattern=False`, `enable_cpu_mem_arena=False`), lazy singleton initialization, and bounded batches (`EMBEDDING_BATCH_SIZE=8`).
3. **Recoverable Per-User FAISS Indexes**: Embeddings (`384 * float32 = 1536 bytes/chunk`) are persisted in PostgreSQL (`paper_chunks.embedding_bytes`). User FAISS `IndexFlatIP` indexes are built on demand in a bounded LRU cache (`FAISS_CACHE_MAX_USERS=5`) and never loaded at startup.
4. **Streaming & Guardrails**: PDF uploads stream to temporary files enforcing `MAX_DOCUMENT_SIZE_MB=15` and `MAX_PDF_PAGES=80`; Sarvam Document AI OCR is bounded to `MAX_OCR_PAGES=10`; temporary files are always deleted in `finally` blocks.
5. **Memory Monitoring**: `app/utils/memory_monitor.py` tracks startup, current, and peak RSS plus per-operation deltas, rejecting new heavy work with HTTP `503` if RSS exceeds `MEMORY_SOFT_LIMIT_MB=420`. Admin diagnostics are exposed at `GET /api/health/diagnostics`.

---

## Measured Memory Benchmarks

Measured locally using `backend/scripts/benchmark_memory.py` (Python 3.14.3, `onnxruntime 1.32.0`, `faiss-cpu 1.16.1`, 20-page PDF producing 40 chunks):

| Stage | Measured RSS (MB) |
| --- | ---: |
| Startup RSS (FastAPI + core imports, lazy ONNX unloaded) | 139.07 MB |
| After 20-page `pypdf` extraction & chunking | 159.06 MB |
| After lazy quantized ONNX load + 40-chunk embedding inference | 203.27 MB |
| After FAISS `IndexFlatIP(384)` build & search | 203.39 MB |
| After PDF (`reportlab`) + DOCX (`python-docx`) report generation | 207.91 MB |
| After 5 sequential query embeddings | 201.80 MB |
| After 4 concurrent query embeddings | 202.88 MB |
| **Peak RSS observed** | **207.91 MB** |

> **Deployment Note**: While local benchmarks peak at ~208 MB (~304 MB headroom below Render Free's 512 MB limit), actual Linux container RSS under high simultaneous traffic or very large PDFs depends on OS page allocator behavior (`MALLOC_ARENA_MAX=2` is set in `render.yaml`) and PostgreSQL connection load. Keep `MAX_CONCURRENT_PROCESSING=1` and `--workers 1` on Render Free. Also note that local filesystem storage (`UPLOAD_DIR`, defaulting to `backend/uploads/`) **may not persist on hosting platforms with ephemeral filesystems** (such as Render Free web services across restarts/redeploys), and Render Free PostgreSQL databases expire after 30 days.

---

## Project Structure

```text
.
├── backend/
│   ├── alembic/                  # Async Alembic migrations (0001_initial_schema)
│   ├── app/
│   │   ├── core/                 # Config, JWT/bcrypt security, async DB, logging, rate limiting
│   │   ├── models/               # SQLAlchemy 2.0 models (11 tables)
│   │   ├── routes/               # FastAPI routers (auth, papers, chat, summary, comparison, gaps, search, ocr, translation, audio, reports, dashboard, health)
│   │   ├── schemas/              # Pydantic v2 request/response schemas
│   │   ├── services/             # Business logic, Sarvam AI integration, ONNX, FAISS, local storage
│   │   ├── utils/                # MemoryMonitor, chunking, validators
│   │   └── main.py               # FastAPI app factory & CORS
│   ├── scripts/
│   │   ├── download_onnx_model.py
│   │   └── benchmark_memory.py
│   ├── tests/
│   ├── Procfile
│   ├── render.yaml
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/           # Reusable UI system, BrandLogo, ProtectedRoute
│   │   ├── context/              # AuthContext, ToastContext
│   │   ├── hooks/                # useAuth, useToast
│   │   ├── layouts/              # DashboardLayout
│   │   ├── pages/                # Landing, Auth, and 11 Dashboard workspace pages
│   │   ├── services/             # Typed API client and endpoint wrappers
│   │   ├── types/                # TypeScript domain interfaces
│   │   └── utils/                # Formatting helpers
│   ├── vercel.json
│   └── .env.example
├── render.yaml
└── .env.example
```

---

## Local Development Setup

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_onnx_model.py --output-dir ./models/all-MiniLM-L6-v2-onnx
cp .env.example .env
# Edit .env with your DATABASE_URL, SARVAM_API_KEY, JWT_SECRET, and optional UPLOAD_DIR
python -m alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Visit `http://localhost:5173`. Vite proxies `/api/*` requests to `http://localhost:8000` during local development.

---

## Environment Variables

See `.env.example` and `backend/.env.example` for the complete template:

- `DATABASE_URL`: PostgreSQL connection string (`postgresql://...` normalized automatically to `postgresql+asyncpg://`).
- `SARVAM_API_KEY`: Sarvam AI subscription key (Chat, Document AI OCR, Text Translate, Bulbul TTS).
- `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`: JWT signing settings.
- `FRONTEND_ORIGIN`: Allowed CORS origin(s) (e.g., `https://indicresearchmind.vercel.app`).
- `UPLOAD_DIR`: Local directory for uploaded PDFs, generated reports, and audio files (defaults to `backend/uploads/`). Note: ephemeral hosting filesystems do not persist local files across redeploys or restarts.
- `USE_ONNX`, `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL_DIR`, `EMBEDDING_BATCH_SIZE`, `VECTOR_ADD_BATCH_SIZE`: Embedding configuration.
- `MAX_CONCURRENT_PROCESSING`, `MAX_DOCUMENT_SIZE_MB`, `MAX_PDF_PAGES`, `MAX_OCR_PAGES`, `MEMORY_LIMIT_MB`, `MEMORY_SOFT_LIMIT_MB`: Render Free resource guardrails.

---

## Verification & Testing

### Backend Integration & Isolation Tests

```bash
cd backend
python -m pytest -v tests/
```

### Memory Benchmark

```bash
cd backend
python scripts/benchmark_memory.py
```

### Frontend Production Build

```bash
cd frontend
npm run build
```

---

## Production Deployment

1. **Managed PostgreSQL**: Provision a PostgreSQL instance (e.g., Neon, Supabase, or Render PostgreSQL) and copy the connection URI to `DATABASE_URL`.
2. **Local File Storage**: Files are stored under `UPLOAD_DIR` (default `backend/uploads/`). If deploying to a host with an ephemeral filesystem, attach a persistent disk mounted at `UPLOAD_DIR` so uploaded PDFs and artifacts survive restarts.
3. **Backend on Render**:
   - Connect the repository using the root `render.yaml` (`rootDir: backend`).
   - Build command installs `requirements.txt`, downloads the quantized ONNX model (~22 MB), and runs `python -m alembic upgrade head`.
   - Start command launches a single worker: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --limit-concurrency 16 --timeout-keep-alive 30`.
4. **Frontend on Vercel**:
   - Set Root Directory to `frontend`.
   - Set `VITE_API_BASE_URL` to your Render backend URL (e.g., `https://indicresearchmind-api.onrender.com`).
   - `frontend/vercel.json` handles client-side SPA routing rewrites.
