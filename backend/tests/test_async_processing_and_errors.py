"""Targeted tests for async PDF processing, job status, failures, auth expiry, and ONNX embeddings."""

from __future__ import annotations

import asyncio
import io
import uuid
from datetime import timedelta

import numpy as np
import pytest
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token
from app.models.paper import ResearchPaper
from app.models.processing_job import ProcessingJob
from app.services.embedding_service import embedding_service
from app.services.paper_service import paper_service


def _build_pdf_bytes(title: str, pages_text: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    c.setTitle(title)
    for page_text in pages_text:
        if page_text:
            c.setFont("Helvetica", 11)
            c.drawString(50, 720, page_text)
        c.showPage()
    c.save()
    return buf.getvalue()


async def _poll_until_terminal(
    client, headers: dict[str, str], paper_id: str, timeout: float = 20.0
) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        res = await client.get(f"/api/papers/{paper_id}/status", headers=headers)
        assert res.status_code == 200, res.text
        payload = res.json()
        if payload["status"] in ("completed", "failed"):
            return payload
        await asyncio.sleep(0.08)
    raise AssertionError(f"Paper {paper_id} did not reach terminal state within {timeout}s")


@pytest.mark.asyncio
async def test_auth_protected_routes_and_expired_token(client):
    unauth = await client.get("/api/papers")
    assert unauth.status_code == 401
    assert "Authentication required" in unauth.json()["detail"]

    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "auth_expiry@example.edu",
            "full_name": "Auth Tester",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    expired_token = create_access_token(
        subject=user_id,
        expires_delta=timedelta(minutes=-5),
    )
    expired_res = await client.get(
        "/api/papers",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401
    assert "expired" in expired_res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_async_upload_job_polling_reprocess_and_duplicate_guard(client):
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "async_flow@example.edu",
            "full_name": "Async Flow Researcher",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    pdf_bytes = _build_pdf_bytes(
        "Asynchronous Pipeline Paper",
        [
            "Low-memory ONNX inference enables semantic search on constrained cloud instances. "
            "Background processing prevents HTTP gateway timeouts during PDF ingestion."
        ],
    )

    upload_resp = await client.post(
        "/api/papers/upload",
        headers=headers,
        files={"file": ("async_paper.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Async Pipeline Study", "language": "en-IN"},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    created = upload_resp.json()
    assert created["status"] == "pending"
    assert created["latest_job"] is not None
    assert created["latest_job"]["status"] == "queued"
    paper_id = created["id"]
    job_id = created["latest_job"]["id"]

    # Duplicate reprocess while active must return 409 Conflict
    dup_reprocess = await client.post(
        f"/api/papers/{paper_id}/reprocess",
        headers=headers,
    )
    assert dup_reprocess.status_code == 409

    # Poll status until completion
    final_status = await _poll_until_terminal(client, headers, paper_id)
    assert final_status["status"] == "completed"
    assert final_status["page_count"] == 1
    assert final_status["chunk_count"] >= 1
    assert final_status["latest_job"]["status"] == "completed"
    assert final_status["latest_job"]["progress_pct"] == 100

    # Job endpoint reflects completion
    job_resp = await client.get(f"/api/papers/jobs/{job_id}", headers=headers)
    assert job_resp.status_code == 200
    assert job_resp.json()["status"] == "completed"
    assert job_resp.json()["progress_pct"] == 100

    # Reprocess after completion queues a fresh background job and completes
    reproc = await client.post(f"/api/papers/{paper_id}/reprocess", headers=headers)
    assert reproc.status_code == 200
    assert reproc.json()["status"] == "pending"
    assert reproc.json()["latest_job"]["id"] != job_id
    reproc_final = await _poll_until_terminal(client, headers, paper_id)
    assert reproc_final["status"] == "completed"


@pytest.mark.asyncio
async def test_failed_pdf_processing_and_empty_pdf_failure(client):
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "failed_pdf@example.edu",
            "full_name": "Failure Tester",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # 1. Corrupt PDF with valid magic header -> upload succeeds, background job fails cleanly
    corrupt_bytes = b"%PDF-1.4\nthis-is-corrupt-binary-content-without-xref-or-pages"
    corrupt_up = await client.post(
        "/api/papers/upload",
        headers=headers,
        files={"file": ("corrupt.pdf", corrupt_bytes, "application/pdf")},
        data={"title": "Corrupt PDF"},
    )
    assert corrupt_up.status_code == 201
    corrupt_id = corrupt_up.json()["id"]

    corrupt_status = await _poll_until_terminal(client, headers, corrupt_id)
    assert corrupt_status["status"] == "failed"
    assert corrupt_status["error_message"]
    assert corrupt_status["latest_job"]["status"] == "failed"
    assert corrupt_status["latest_job"]["error_message"]

    # 2. Blank PDF with OCR disabled -> fails with informative message
    blank_pdf = _build_pdf_bytes("Blank PDF", [""])
    blank_up = await client.post(
        "/api/papers/upload",
        headers=headers,
        files={"file": ("blank.pdf", blank_pdf, "application/pdf")},
        data={"title": "Blank PDF", "use_ocr_if_scanned": "false"},
    )
    assert blank_up.status_code == 201
    blank_id = blank_up.json()["id"]

    blank_status = await _poll_until_terminal(client, headers, blank_id)
    assert blank_status["status"] == "failed"
    assert "no extractable text" in blank_status["error_message"].lower()
    assert blank_status["latest_job"]["status"] == "failed"


@pytest.mark.asyncio
async def test_recover_stale_jobs_on_startup(client):
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "stale_recovery@example.edu",
            "full_name": "Stale Recovery",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    paper_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as db:
        db.add(
            ResearchPaper(
                id=paper_id,
                user_id=user_id,
                title="Interrupted Paper",
                tags=[],
                language="en-IN",
                original_filename="interrupted.pdf",
                storage_key=f"papers/{user_id}/{paper_id}_interrupted.pdf",
                file_size_bytes=1234,
                status="processing",
            )
        )
        db.add(
            ProcessingJob(
                id=job_id,
                user_id=user_id,
                paper_id=paper_id,
                job_type="pdf_ingest",
                status="processing",
                progress_pct=45,
            )
        )
        await db.commit()

    recovered = await paper_service.recover_stale_jobs()
    assert recovered >= 1

    status_resp = await client.get(f"/api/papers/{paper_id}/status", headers=headers)
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["status"] == "failed"
    assert "restart" in body["error_message"].lower()
    assert body["latest_job"]["status"] == "failed"


@pytest.mark.asyncio
async def test_onnx_embedding_generation():
    texts = [
        "Quantized ONNX Runtime executes transformer embeddings efficiently on CPU.",
        "CPU inference with quantized ONNX models generates compact vector embeddings.",
        "Photosynthesis converts solar energy into chemical glucose in plant chloroplasts.",
    ]
    vectors = await embedding_service.embed_texts(texts)
    assert vectors.shape == (3, 384)
    assert vectors.dtype == np.float32

    norms = np.linalg.norm(vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-4)

    sim_related = float(np.dot(vectors[0], vectors[1]))
    sim_unrelated = float(np.dot(vectors[0], vectors[2]))
    assert sim_related > sim_unrelated + 0.2

    query_vec = await embedding_service.embed_query("ONNX CPU transformer embeddings")
    assert query_vec.shape == (384,)
    assert np.isclose(np.linalg.norm(query_vec), 1.0, atol=1e-4)


@pytest.mark.asyncio
async def test_lightweight_liveness_and_readiness_endpoints(client, monkeypatch):
    # /api/health/live responds immediately without touching DB or loading ONNX
    live = await client.get("/api/health/live")
    assert live.status_code == 200
    live_data = live.json()
    assert live_data["status"] == "ok"
    assert "timestamp" in live_data

    # /api/health/ready verifies DB connectivity
    ready = await client.get("/api/health/ready")
    assert ready.status_code == 200
    ready_data = ready.json()
    assert ready_data["status"] == "healthy"
    assert ready_data["database_connected"] is True

    # Simulate DB failure -> /api/health/ready returns 503 degraded
    from app.core.database import get_db
    from app.main import app

    class BrokenSession:
        async def execute(self, *_args, **_kwargs):
            raise RuntimeError("DB unreachable")

    prev_override = app.dependency_overrides.get(get_db)

    async def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        degraded = await client.get("/api/health/ready")
        assert degraded.status_code == 503
        assert degraded.json()["status"] == "degraded"
        assert degraded.json()["database_connected"] is False
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)


def test_lazy_startup_imports_without_heavy_libs():
    import subprocess
    import sys
    from pathlib import Path

    backend_dir = Path(__file__).resolve().parent.parent
    code = (
        "import os, sys; "
        "os.environ['ENVIRONMENT']='test'; "
        f"sys.path.insert(0, {str(backend_dir)!r}); "
        "import app.main; "
        "from app.services.embedding_service import embedding_service; "
        "heavy = [m for m in ('numpy','onnxruntime','tokenizers','faiss','pypdf','reportlab','docx','alembic','sarvamai') if m in sys.modules]; "
        "assert not heavy, f'Unexpected heavy startup imports: {heavy}'; "
        "assert embedding_service.is_loaded is False"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"


@pytest.mark.asyncio
async def test_anonymous_visitor_session_persistence_and_isolation(client):
    visitor_a = str(uuid.uuid4())
    secret_a = "a" * 64
    visitor_b = str(uuid.uuid4())
    secret_b = "b" * 64

    # 1. Supplying X-Visitor-Id alone without Bearer JWT is rejected (401)
    no_jwt = await client.get("/api/papers", headers={"X-Visitor-Id": visitor_a})
    assert no_jwt.status_code == 401

    # 2. Register anonymous Visitor A
    sess_a = await client.post(
        "/api/auth/visitor",
        json={"visitor_id": visitor_a, "visitor_secret": secret_a},
    )
    assert sess_a.status_code == 200, sess_a.text
    token_a = sess_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}", "X-Visitor-Id": visitor_a}

    # 3. Attacker knowing visitor_a UUID but wrong secret is rejected (401)
    hijack = await client.post(
        "/api/auth/visitor",
        json={"visitor_id": visitor_a, "visitor_secret": "wrong-" + ("z" * 58)},
    )
    assert hijack.status_code == 401

    # 4. Visitor A uploads a PDF
    pdf_bytes = _build_pdf_bytes(
        "Visitor A Private Paper",
        ["Visitor A confidential experiment on Marathi speech recognition."],
    )
    up_a = await client.post(
        "/api/papers/upload",
        headers=headers_a,
        files={"file": ("visitor_a.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Visitor A Paper"},
    )
    assert up_a.status_code == 201
    paper_a_id = up_a.json()["id"]
    status_a = await _poll_until_terminal(client, headers_a, paper_a_id)
    assert status_a["status"] == "completed"

    # 5. Visitor B session cannot access Visitor A's paper or spoof Visitor A header
    sess_b = await client.post(
        "/api/auth/visitor",
        json={"visitor_id": visitor_b, "visitor_secret": secret_b},
    )
    assert sess_b.status_code == 200
    token_b = sess_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}", "X-Visitor-Id": visitor_b}

    list_b = await client.get("/api/papers", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_a_by_b = await client.get(f"/api/papers/{paper_a_id}", headers=headers_b)
    assert get_a_by_b.status_code == 404

    spoof_header = await client.get(
        "/api/papers",
        headers={"Authorization": f"Bearer {token_b}", "X-Visitor-Id": visitor_a},
    )
    assert spoof_header.status_code == 403

    # 6. Visitor A revisits with same (visitor_id, visitor_secret) and recovers history
    revisit_a = await client.post(
        "/api/auth/visitor",
        json={"visitor_id": visitor_a, "visitor_secret": secret_a},
    )
    assert revisit_a.status_code == 200
    new_token_a = revisit_a.json()["access_token"]
    list_a = await client.get(
        "/api/papers",
        headers={"Authorization": f"Bearer {new_token_a}", "X-Visitor-Id": visitor_a},
    )
    assert list_a.status_code == 200
    assert len(list_a.json()) == 1
    assert list_a.json()[0]["id"] == paper_a_id
