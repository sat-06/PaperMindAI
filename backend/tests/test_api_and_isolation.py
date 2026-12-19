"""Integration tests: health, auth, storage guards, PDF ingestion, ONNX+FAISS, and user isolation."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path

import pytest
from fastapi import HTTPException
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from sqlalchemy import update

from app.core.config import get_settings
from app.models.user import User
from app.services.storage_service import LocalStorageService


async def wait_for_paper_status(client, headers: dict[str, str], paper_id: str, timeout: float = 20.0) -> dict:
    """Poll /api/papers/{paper_id}/status until completed or failed."""
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        resp = await client.get(f"/api/papers/{paper_id}/status", headers=headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        if data["status"] in ("completed", "failed"):
            return data
        await asyncio.sleep(0.1)
    raise AssertionError(f"Timed out waiting for paper {paper_id} to finish processing")


def make_sample_pdf_bytes(title: str, body_paragraphs: list[str]) -> bytes:
    """Create a real multi-page PDF in memory using reportlab for pypdf extraction tests."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    c.setTitle(title)
    c.setAuthor("Dr. Test Researcher")
    for idx, text in enumerate(body_paragraphs, start=1):
        c.setFont("Helvetica-Bold", 14)
        c.drawString(50, 740, f"{title} - Page {idx}")
        c.setFont("Helvetica", 11)
        y = 710
        words = text.split()
        line = ""
        for w in words:
            if len(line) + len(w) + 1 > 85:
                c.drawString(50, y, line)
                y -= 16
                line = w
            else:
                line = f"{line} {w}".strip()
        if line:
            c.drawString(50, y, line)
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.mark.asyncio
async def test_health_and_admin_diagnostics(client, db_session):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True

    # Register regular user -> diagnostics should be 403
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "user_diag@example.com",
            "full_name": "Diag User",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    diag_denied = await client.get(
        "/api/health/diagnostics", headers={"Authorization": f"Bearer {token}"}
    )
    assert diag_denied.status_code == 403

    # Elevate user to admin in DB -> diagnostics returns RSS snapshot
    await db_session.execute(
        update(User).where(User.email == "user_diag@example.com").values(is_admin=True)
    )
    await db_session.commit()
    diag_ok = await client.get(
        "/api/health/diagnostics", headers={"Authorization": f"Bearer {token}"}
    )
    assert diag_ok.status_code == 200
    snap = diag_ok.json()
    assert snap["current_rss_mb"] > 0
    assert snap["memory_limit_mb"] == 512


@pytest.mark.asyncio
async def test_auth_and_profile_flow(client):
    r1 = await client.post(
        "/api/auth/register",
        json={
            "email": "alice@iitb.ac.in",
            "full_name": "Alice Rao",
            "password": "ResearchPassword99!",
            "institution": "IIT Bombay",
        },
    )
    assert r1.status_code == 201
    token = r1.json()["access_token"]

    # Duplicate email -> 409
    r_dup = await client.post(
        "/api/auth/register",
        json={
            "email": "alice@iitb.ac.in",
            "full_name": "Alice Duplicate",
            "password": "ResearchPassword99!",
        },
    )
    assert r_dup.status_code == 409

    # Wrong password -> 401
    bad_login = await client.post(
        "/api/auth/login",
        json={"email": "alice@iitb.ac.in", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login + profile update
    ok_login = await client.post(
        "/api/auth/login",
        json={"email": "alice@iitb.ac.in", "password": "ResearchPassword99!"},
    )
    assert ok_login.status_code == 200
    patch_res = await client.patch(
        "/api/auth/me",
        json={"preferred_language": "hi-IN", "research_focus": "Indic NMT"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["preferred_language"] == "hi-IN"


@pytest.mark.asyncio
async def test_pdf_upload_onnx_faiss_search_and_user_isolation(client):
    # Register User A and User B
    ra = await client.post(
        "/api/auth/register",
        json={
            "email": "researcher_a@uni.edu",
            "full_name": "Researcher A",
            "password": "PasswordA123!",
        },
    )
    rb = await client.post(
        "/api/auth/register",
        json={
            "email": "researcher_b@uni.edu",
            "full_name": "Researcher B",
            "password": "PasswordB123!",
        },
    )
    token_a = ra.json()["access_token"]
    token_b = rb.json()["access_token"]

    pdf_bytes = make_sample_pdf_bytes(
        "IndicTrans2 Multilingual Evaluation",
        [
            (
                "Neural machine translation across 22 scheduled Indian languages requires "
                "script unification and balanced sentencepiece subword vocabularies. "
                "Experiments demonstrate substantial BLEU improvements on low-resource pairs "
                "including Assamese, Maithili, and Santali."
            ),
            (
                "Limitations include domain shift on noisy historical OCR transcripts "
                "and higher inference latency for long document contexts."
            ),
        ],
    )

    # Reject non-PDF upload by magic header and by extension
    bad_upload = await client.post(
        "/api/papers/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("not_a_pdf.pdf", b"plain text content", "application/pdf")},
    )
    assert bad_upload.status_code == 400

    bad_ext = await client.post(
        "/api/papers/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("notes.txt", b"%PDF-1.4 fake", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Valid upload by User A
    up = await client.post(
        "/api/papers/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("indictrans2.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "IndicTrans2 Study",
            "authors": "Gala et al.",
            "publication_year": "2024",
            "tags": "nmt,indic",
            "language": "en-IN",
        },
    )
    assert up.status_code == 201, up.text
    paper = up.json()
    assert paper["status"] == "pending"
    assert paper["latest_job"]["status"] == "queued"
    paper_id = paper["id"]
    assert paper["download_url"] == f"/api/papers/{paper_id}/download"

    status_data = await wait_for_paper_status(client, {"Authorization": f"Bearer {token_a}"}, paper_id)
    assert status_data["status"] == "completed", status_data
    assert status_data["page_count"] == 2
    assert status_data["chunk_count"] >= 2
    assert status_data["latest_job"]["status"] == "completed"
    assert status_data["latest_job"]["progress_pct"] == 100

    # Download returns valid local PDF bytes
    dl = await client.get(
        f"/api/papers/{paper_id}/download",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dl.status_code == 200
    assert dl.content[:5] == b"%PDF-"

    # Duplicate original filename succeeds without overwriting the first paper
    up_dup = await client.post(
        "/api/papers/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("indictrans2.pdf", pdf_bytes, "application/pdf")},
        data={"title": "IndicTrans2 Study Copy", "language": "en-IN"},
    )
    assert up_dup.status_code == 201
    dup_id = up_dup.json()["id"]
    assert dup_id != paper_id
    dup_status = await wait_for_paper_status(client, {"Authorization": f"Bearer {token_a}"}, dup_id)
    assert dup_status["status"] == "completed"

    # User A semantic search finds relevant chunk
    search_a = await client.post(
        "/api/search",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "script unification and BLEU improvements for Assamese", "top_k": 5},
    )
    assert search_a.status_code == 200
    assert search_a.json()["total_hits"] >= 1

    # User A can rebuild FAISS index cleanly from DB
    rebuild = await client.post(
        "/api/search/rebuild-index",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert rebuild.status_code == 200
    assert rebuild.json()["indexed_chunks"] >= 2

    # User B CANNOT view, search, download, or delete User A's paper
    assert (
        await client.get(f"/api/papers/{paper_id}", headers={"Authorization": f"Bearer {token_b}"})
    ).status_code == 404
    assert (
        await client.get(
            f"/api/papers/{paper_id}/download", headers={"Authorization": f"Bearer {token_b}"}
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/papers/{paper_id}", headers={"Authorization": f"Bearer {token_b}"})
    ).status_code == 404
    search_b = await client.post(
        "/api/search",
        headers={"Authorization": f"Bearer {token_b}"},
        json={"query": "IndicTrans2 Assamese", "top_k": 5},
    )
    assert search_b.status_code == 200
    assert search_b.json()["total_hits"] == 0

    # Deleting first paper leaves the duplicate paper's file intact on disk
    del_a = await client.delete(
        f"/api/papers/{paper_id}", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert del_a.status_code == 204
    dl_dup = await client.get(
        f"/api/papers/{dup_id}/download",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dl_dup.status_code == 200
    assert dl_dup.content[:5] == b"%PDF-"

    # Clean up duplicate paper
    assert (
        await client.delete(f"/api/papers/{dup_id}", headers={"Authorization": f"Bearer {token_a}"})
    ).status_code == 204


def test_local_storage_safety_and_missing_files(monkeypatch, tmp_path):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    svc = LocalStorageService()

    # Path traversal is rejected
    with pytest.raises(HTTPException) as exc_info:
        svc.resolve_path("../outside.pdf")
    assert exc_info.value.status_code == 400

    # Missing file raises 404 cleanly
    with pytest.raises(HTTPException) as missing_exc:
        svc.get_existing_path("papers/nonexistent.pdf")
    assert missing_exc.value.status_code == 404

    # Default UPLOAD_DIR resolves to backend/uploads
    monkeypatch.setenv("UPLOAD_DIR", "")
    get_settings.cache_clear()
    default_dir = get_settings().resolved_upload_dir
    assert default_dir.name == "uploads"
    assert default_dir.parent.name == "backend"

    # Restore test upload dir
    monkeypatch.setenv("UPLOAD_DIR", str(Path(__file__).resolve().parent.parent / "test_uploads"))
    get_settings.cache_clear()
