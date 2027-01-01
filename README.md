# PaperMindAI

### AI-Powered Academic Research Workspace

[![CI](https://github.com/sat-06/PaperMindAI/actions/workflows/ci.yml/badge.svg)](https://github.com/sat-06/PaperMindAI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-teal.svg)](LICENSE)

**PaperMindAI** is an open-source, full-stack academic research workspace that brings together PDF ingestion, Document AI OCR, quantized ONNX semantic embeddings, per-user FAISS vector search, citation-grounded RAG chat, structured summarization, multi-paper comparison, research gap analysis, Indic language translation, audio briefings, and PDF/DOCX report export.

Built to run cleanly on **free/low-cost cloud infrastructure** (Vercel + Render Free 512 MB RAM) and usable immediately in **Demo Mode** without setup or login.

- **Live Application:** https://papermindai-frontend.vercel.app/
- **Backend Swagger API Docs:** https://papermindai-backend-sjz6.onrender.com/docs
- **Source Repository:** https://github.com/sat-06/PaperMindAI

---

## Problem Statement & Objectives

Researchers, students, and labs—especially those working across English and Indian regional literature—frequently juggle disconnected tools for reading lengthy PDFs, digitizing scanned archival documents, tracking citations across multiple papers, identifying research gaps, and translating findings into regional languages.

PaperMindAI addresses this by providing a unified, verifiable research pipeline that:

1. **Grounds answers in retrieved sources** with explicit paper titles, page numbers, and similarity scores.
2. **Separates paper-supported evidence from AI-proposed hypotheses** in research gap analyses.
3. **Supports Indic languages** via Sarvam AI Document Intelligence, Mayura Translation, and Bulbul TTS.
4. **Minimizes memory footprint** using streaming PDF validation, quantized ONNX (`all-MiniLM-L6-v2`) embeddings, and on-demand FAISS index recovery.

---

## Key Features

- **Digital & Scanned PDF Ingestion:** Streams PDFs safely (`MAX_DOCUMENT_SIZE_MB=15`, `MAX_PDF_PAGES=80`), extracts digital text page-by-page with `pypdf`, and falls back to Sarvam Document AI OCR (`MAX_OCR_PAGES=10`) for scanned papers.
- **Citation-Grounded RAG Chat:** Multi-paper conversational Q&A backed by hybrid FAISS and BM25 retrieval and `sarvam-105b` with inline `[Source N]` citations and follow-up suggestions.
- **Structured Summarization:** Generates concise overviews, detailed analyses, objectives, methodologies, findings, limitations, and conclusions.
- **Multi-Paper Comparison Matrix:** Compares 2–6 papers side-by-side across objectives, methodologies, datasets, models, results, limitations, and contributions.
- **Research Gap Analysis:** Surfaces common themes, limitations, conflicting findings, and research opportunities while separating `source_supported_claims` from `ai_suggestions`.
- **Hybrid Passage Search:** Natural-language and exact-term search across user-isolated 384-dimensional FAISS and BM25 indexes.
- **Indic Language Translation:** Translates abstracts and notes across 10 Indic languages (`hi-IN`, `bn-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `od-IN`, `pa-IN`, `ta-IN`, `te-IN`) with formal, colloquial, and code-mixed modes.
- **Multilingual Audio Briefings:** Converts summaries into downloadable WAV briefings via Sarvam Bulbul TTS (`en-IN` + 10 Indic languages).
- **Publication-Ready Exports:** Generates formatted PDF (`reportlab`) and DOCX (`python-docx`) reports.
- **Instant Demo Mode + Anonymous Visitor Workspaces:** Explore bundled sample data offline or switch to Live Mode with isolated browser-scoped visitor sessions.

---

## System Architecture

```mermaid
flowchart TD
    A["Researcher Browser"] --> B["React + TypeScript + Vite Frontend"]
    B -->|"Demo Mode"| D1["Bundled Sample Data"]
    B -->|"Live Mode (JWT + X-Visitor-Id)"| C["FastAPI Backend"]
    C --> D["pypdf Streaming Extractor"]
    C --> E["Sarvam Document AI OCR"]
    D --> F["Paragraph-Aware Chunking"]
    E --> F
    F --> G["Quantized ONNX all-MiniLM-L6-v2 (384-d)"]
    G --> H["SQLAlchemy + Alembic (SQLite dev / PostgreSQL prod)"]
    H -->|"Rebuild on demand"| I["Per-User FAISS CPU Index"]
    I --> J["Grounded RAG & Analysis Services"]
    J --> K["Sarvam AI (Chat / Translate / TTS)"]
    C --> L["PDF & DOCX Report Builder"]
```

For deep architectural details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 6, Tailwind CSS, React Router v7, Recharts, Lucide Icons |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`) |
| **Database & Migrations** | SQLAlchemy 2.0 (async), Alembic, `aiosqlite` (local dev/tests), `asyncpg` (PostgreSQL prod) |
| **Embeddings & Vector Search** | Quantized `all-MiniLM-L6-v2` via `onnxruntime` + `tokenizers`, `faiss-cpu`, `numpy` |
| **PDF & Report Generation** | `pypdf`, `reportlab`, `python-docx` |
| **AI & Indic Services** | `sarvamai` SDK (Chat `sarvam-105b`, Doc AI OCR, Translate `mayura:v1`, TTS `bulbul:v3`) |
| **Security & Ops** | PyJWT, bcrypt, sliding-window rate limiting, RSS `psutil` memory guardrails |
| **Deployment** | Vercel (Frontend), Render (Backend) |

---

## Repository Structure

```text
PaperMindAI/
├── .github/
│   ├── ISSUE_TEMPLATE/         # Bug report & feature request templates
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # GitHub Actions CI (Ruff, Pytest, Typecheck, Build)
├── backend/
│   ├── alembic/                # Database migrations
│   ├── app/
│   │   ├── core/               # Config, async DB, logging, rate limiter, JWT security
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── routes/             # FastAPI route handlers (/api/*)
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   ├── services/           # RAG, PDF, OCR, ONNX, FAISS, Sarvam, Report services
│   │   ├── utils/              # Chunking, memory monitor, upload/language validators
│   │   └── main.py             # FastAPI app factory & lifespan
│   ├── scripts/
│   │   ├── download_onnx_model.py
│   │   └── benchmark_memory.py
│   ├── tests/                  # Pytest suite (runs offline with mocked Sarvam calls)
│   ├── pyproject.toml          # Ruff & Pytest config
│   ├── requirements.txt        # Production runtime dependencies
│   ├── requirements-dev.txt    # Dev/test/lint dependencies
│   └── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   └── ROADMAP.md
├── frontend/
│   ├── src/
│   │   ├── components/         # UI primitives, ErrorBoundary, BrandLogo
│   │   ├── context/            # AuthContext (Demo/Live), ToastContext
│   │   ├── data/               # Bundled offline demo dataset
│   │   ├── layouts/            # Responsive DashboardLayout
│   │   ├── pages/              # Landing & workspace pages
│   │   ├── services/           # Resilient API client & domain wrappers
│   │   └── types/              # TypeScript interfaces
│   ├── tests/                  # Node test runner suites
│   ├── package.json
│   └── .env.example
├── .env.example
├── .gitignore
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
└── render.yaml
```

---

## Local Development Setup

### Prerequisites

- **Python 3.11+** (3.12 or 3.13 recommended)
- **Node.js 20+** and npm
- **Git**
- *(Optional)* A **Sarvam AI API key** for live chat, OCR, translation, and TTS. Demo Mode and all automated tests work without an API key.

### 1. Clone the Repository

```bash
git clone https://github.com/sat-06/PaperMindAI.git
cd PaperMindAI
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **Linux / macOS:** `source .venv/bin/activate`

Install dependencies (use `requirements-dev.txt` if running tests/linting):

```bash
pip install -r requirements-dev.txt
```

Configure environment variables:

```bash
cp .env.example .env
```

For quick local development without PostgreSQL, set `DATABASE_URL=sqlite+aiosqlite:///./indicresearchmind_dev.db` (the default in `config.py`). Add your `SARVAM_API_KEY` if you want live AI calls.

Download and verify the quantized ONNX embedding model (~23 MB):

```bash
python scripts/download_onnx_model.py --output-dir ./models/all-MiniLM-L6-v2-onnx
```

Run Alembic migrations and start the API:

```bash
python -m alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- Backend API: `http://localhost:8000`
- Swagger Docs: `http://localhost:8000/docs`

### 3. Frontend Setup

In a new terminal:

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to `http://localhost:8000` during local development.

---

## Environment Variables

See [.env.example](.env.example) and [backend/.env.example](backend/.env.example) for the complete reference. Key variables:

| Variable | Description | Required in Prod |
|---|---|---|
| `ENVIRONMENT` | `development`, `test`, `staging`, or `production` | Yes |
| `DATABASE_URL` | PostgreSQL URL (`postgresql://...`) or SQLite (`sqlite+aiosqlite:///...`) | Yes |
| `SARVAM_API_KEY` | Sarvam AI subscription key for Chat, Doc AI OCR, Translate, TTS | For live AI |
| `JWT_SECRET` | Random secret (`>= 32` chars). Startup fails in prod/staging if left at dev default | Yes |
| `FRONTEND_ORIGIN` | Comma-separated allowed CORS origin(s), e.g. `https://papermindai-frontend.vercel.app` | Yes |
| `EMBEDDING_MODEL_DIR` | Path to downloaded ONNX model directory (`./models/all-MiniLM-L6-v2-onnx`) | Yes |
| `UPLOAD_DIR` | Local storage root (`./uploads` in Render) | Optional |

Frontend (`frontend/.env`):
- `VITE_API_BASE_URL` — Backend origin URL (e.g. `http://localhost:8000` locally or your Render URL on Vercel).

---

## Testing & Code Quality

### Backend

```bash
cd backend
ruff check app tests scripts
pytest -v
```

### Offline retrieval benchmark

From `backend/`, after the one-time ONNX model download above, run
`python -m scripts.benchmark_retrieval --top-k 3`. It uses local embeddings,
an in-memory SQLite database and the application's search, once with FAISS alone
(`dense`) and once combined with BM25 (`hybrid`). It needs no
Sarvam key, uploaded papers or network connection.

The [fixture](backend/scripts/retrieval_cases.json) contains four fictional
transport studies. Excerpts from their methods, results and limitations
sections describe sampling periods, confidence intervals and selection bias.
All text and numbers are synthetic. Each excerpt occupies one page and yields
one chunk, identified by paper and one-based page number. Nine questions
require one page each, and three of them name a device or dataset. Two
comparisons require a page from each bus study.

The JSON maps every required page to its first one-based `[Source N]` position
in the retrieved context. For example, if a comparison retrieves
`["city:2", "rail:2"]`, then `evidence_sources` is
`{"rural:2": null, "city:2": 1}`. The first result is relevant but the rural
estimate cannot be cited from this context.

Each report gives each question equal weight in four measures.

- **Recall@k** is the fraction of expected IDs found in the first k hits.
  Finding just one of two required pages scores 0.5.
- **MRR@k** averages the reciprocal rank of the first relevant hit, with zero
  for a miss. A perfect first hit can still leave a comparison incomplete.
- **Evidence precision@k** is the fraction of distinct retrieved IDs in the
  expected set, or zero for no hits. The example above scores 0.5.
- **Complete evidence@k** is the fraction of questions with every required
  page present. The example above fails this check.

Save the JSON before and after a change. Compare the same fixture, k, model
and tokenizer (see the downloaded manifest) and inspect changed rankings.

These measures test which references are available to cite. To assess a
generated answer separately, map each `[Source N]` to the Nth retrieved ID.
Split the answer into factual claims and mark each as supported, contradicted
or missing evidence against its cited text. Flag invalid references and
check that both studies are covered in comparisons. A retrieval score alone
cannot establish whether a claim is true.

### Frontend

```bash
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Deployment

PaperMindAI uses a zero/low-cost decoupled deployment:

- **Backend (Render):** Configured via [render.yaml](render.yaml). Runs `pip install`, downloads the quantized ONNX model, runs `alembic upgrade head`, and starts single-worker Uvicorn with strict memory guardrails (`MEMORY_LIMIT_MB=512`, `MAX_CONCURRENT_PROCESSING=1`). Health probe: `/api/health/live`.
- **Frontend (Vercel):** Configured via [frontend/vercel.json](frontend/vercel.json) for SPA routing. Set `VITE_API_BASE_URL` in Vercel environment variables to point to the Render backend.

> **Note on Ephemeral Storage:** Render Free does not persist local disk across restarts. Database metadata persists in managed PostgreSQL, while uploaded PDFs, reports, and audio WAVs stored in `UPLOAD_DIR` are ephemeral unless backed by external object storage.

---

## Troubleshooting

- **`ONNX embedding model not found`:** Run `python scripts/download_onnx_model.py --output-dir ./models/all-MiniLM-L6-v2-onnx` inside `backend/`.
- **`SARVAM_API_KEY is not configured` (HTTP 503):** Set a valid `SARVAM_API_KEY` in `backend/.env` (or use Demo Mode on the frontend).
- **`JWT_SECRET must be set ... in production/staging`:** Generate a strong 32+ character secret (`python -c "import secrets; print(secrets.token_hex(32))"`).
- **CORS errors in local dev:** Ensure `FRONTEND_ORIGIN` in `backend/.env` includes `http://localhost:5173`.
- **Slow first response on Render Free:** Free instances sleep when idle; the frontend automatically polls `/api/health/ready` and shows a waking indicator.

---

## Contributing & Roadmap

Contributions are warmly welcome! Please read:

- [CONTRIBUTING.md](CONTRIBUTING.md) — setup, branch/commit conventions, and PR checklist
- [docs/ROADMAP.md](docs/ROADMAP.md) — stability matrix, roadmap, and beginner/intermediate/advanced issue ideas
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) & [SECURITY.md](SECURITY.md)

---

## License

This project is licensed under the [MIT License](LICENSE).

---

## Author

**Satyam Kulkarni**  
AI & Data Science | Machine Learning | Generative AI  
- GitHub: [@sat-06](https://github.com/sat-06)
- LinkedIn: [Connect with me](https://www.linkedin.com/in/satyam-kulkarni-a0a977340/)
- Portfolio: [satyamkulkarni.cv](https://www.satyamkulkarni.cv/)
