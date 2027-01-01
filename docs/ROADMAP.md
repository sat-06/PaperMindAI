# PaperMindAI Roadmap & Contributor Guide

This roadmap tracks component stability, planned milestones, and curated contribution opportunities for open-source contributors and EWoC participants.

---

## 1. Component Stability Assessment

| Area | Status | Notes |
|---|---|---|
| **Core FastAPI Auth & Visitor Isolation** | Stable | JWT auth, `X-Visitor-Id` binding, and per-user data/FAISS isolation are well-tested. |
| **Streaming PDF Upload & `pypdf` Extraction** | Stable | Enforces size, MIME, magic header, page limits, and background job recovery. |
| **ONNX Embeddings & FAISS Vector Search** | Stable | Quantized `all-MiniLM-L6-v2` (384-d) with bounded LRU FAISS cache and DB recovery. |
| **Grounded RAG Chat, Summary, Comparison, Gaps** | Stable (mocked AI in CI) | Real LLM quality depends on `SARVAM_API_KEY` and paper text structure; offline RAG evaluation suite is planned. |
| **PDF & DOCX Report Export** | Stable | Tested end-to-end with `reportlab` and `python-docx`. |
| **Sarvam Document AI OCR, Translate & Bulbul TTS** | Functional / External-API Dependent | Works with valid `SARVAM_API_KEY`; live integration tests require an API key and are skipped/mocked in CI. |
| **Frontend Dual-Mode Workspace (Demo + Live)** | Stable | Builds cleanly with route-level code splitting, ErrorBoundary, and cold-start handling. |
| **Frontend Component / E2E UI Tests** | Needs Expansion | Service/utility tests run via `node --test`, while React component/Playwright UI tests are not yet added. |

---

## 2. Development Roadmap

### Phase 1: Reliability & Developer Experience (Current)
- [x] Security hardening (`JWT_SECRET` production guard, `sort_by` allowlist, sanitized error details)
- [x] Paragraph-preserving text chunking and improved filtered FAISS candidate recall
- [x] Frontend modal accessibility (`Escape` key, ARIA roles), form bounds, and ErrorBoundary
- [x] Ruff linting, expanded pytest/node tests, and GitHub Actions CI

### Phase 2: Retrieval Quality & Evaluation
- [ ] Section-aware academic PDF chunking (detecting Abstract, Methods, Results, References)
- [x] Hybrid keyword (BM25) + FAISS semantic re-ranking for technical acronyms and equations
- [ ] Offline RAG evaluation benchmark harness (citation precision, answer groundedness)
- [ ] Surface OCR page-cap notifications (`MAX_OCR_PAGES`) clearly in paper detail UI

### Phase 3: Workspace UX & Export Polish
- [ ] BibTeX / RIS metadata import and citation export
- [ ] Markdown rendering with syntax/math support in AI Research Assistant answers
- [ ] Confirmation dialogs across all delete actions (summaries, comparisons, gap analyses, audio, reports)
- [ ] React Testing Library or Playwright smoke tests for critical UI workflows

### Phase 4: Deployment & Scalability
- [ ] Optional object storage adapter (S3 / R2 / Supabase Storage) for persistent uploads beyond Render ephemeral disk
- [ ] Async background worker queue option for multi-worker deployments

---

## 3. Recommended Contributor Issues

### Beginner (`good first issue`)

1. **Add delete confirmation dialogs to Summaries, Comparisons, Research Gaps, Audio, and Reports pages**
   - *Area:* Frontend (`frontend/src/pages/*`)
   - *Scope:* Reuse `ConfirmDialog` (already used in `LibraryPage` and `ChatPage`) so destructive deletes require confirmation.
2. **Add `COPY` / BibTeX citation snippet button to Paper Details modal**
   - *Area:* Frontend (`frontend/src/pages/LibraryPage.tsx`, `frontend/src/utils/`)
   - *Scope:* Format paper title, authors, venue, and publication year into a copyable BibTeX entry.
3. **Add OpenAPI response examples and tag descriptions to FastAPI routes**
   - *Area:* Backend (`backend/app/routes/*.py`, `backend/app/schemas/*.py`)
   - *Scope:* Improve `/docs` Swagger developer experience without altering schemas.
4. **Add pagination / limit-offset parameters to `GET /api/papers` and `GET /api/reports`**
   - *Area:* Backend + Frontend
   - *Scope:* Support optional `limit` and `offset` query params with safe defaults.
5. **Expand troubleshooting & FAQ section in `README.md`**
   - *Area:* Documentation
   - *Scope:* Document common Windows/Linux setup issues (Python venv, ONNX download behind proxies, PostgreSQL SSL URLs).

### Intermediate

6. **Render assistant markdown responses safely in `ChatPage.tsx`**
   - *Area:* Frontend (`frontend/src/pages/ChatPage.tsx`)
   - *Scope:* Render headings, bullet lists, and inline `[Source N]` badges cleanly without introducing XSS vulnerabilities.
7. **Add visual notice when a scanned PDF exceeds `MAX_OCR_PAGES`**
   - *Area:* Backend (`paper_service.py` / schema) + Frontend (`LibraryPage.tsx`)
   - *Scope:* Inform users when only the first 10 pages were OCR-processed due to free-tier limits.
8. **Add React component tests for `LibraryPage`, `TranslationPage`, and `Modal` validation**
   - *Area:* Frontend Testing
   - *Scope:* Add lightweight DOM/component tests in CI.
9. **Add paper metadata editing modal in `LibraryPage.tsx`**
   - *Area:* Frontend (`LibraryPage.tsx` -> `papersApi.update`)
   - *Scope:* Wire `PATCH /api/papers/{paper_id}` (already implemented on the backend!) to an edit form in the Paper Detail modal.

### Advanced (AI/ML & Architecture)

10. **Section-aware academic chunking & metadata extraction**
    - *Area:* AI/ML (`backend/app/utils/chunking.py`, `backend/app/services/pdf_service.py`)
    - *Scope:* Detect common paper sections (Abstract, Introduction, Methodology, Results, Limitations, Conclusion) and attach section tags to chunks so summarization and gap analysis prioritize key sections.
11. **Hybrid BM25 + FAISS dense retrieval with Reciprocal Rank Fusion (RRF)**
    - *Area:* AI/ML (`backend/app/services/vector_service.py`)
    - *Scope:* Combine lightweight lexical matching with 384-d ONNX cosine similarity for better exact-term/acronym recall while staying within 512 MB RAM.
12. **Pluggable S3-compatible object storage backend**
    - *Area:* Backend (`backend/app/services/storage_service.py`)
    - *Scope:* Add an optional S3/R2 storage provider behind `STORAGE_PROVIDER=local|s3` while keeping `local` as the zero-cost default.
13. **Offline RAG evaluation script**
    - *Area:* AI/ML & Testing (`backend/scripts/`)
    - *Scope:* Build a reproducible benchmark evaluating chunk retrieval recall@k and citation faithfulness across sample academic PDFs.
