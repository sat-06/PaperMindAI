"""End-to-end tests for RAG chat, summaries, comparisons, gap analysis, translation, audio, and reports."""

from __future__ import annotations

import base64
import io
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.test_api_and_isolation import make_sample_pdf_bytes, wait_for_paper_status


def make_tiny_wav_base64() -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 400)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.mark.asyncio
async def test_full_research_pipeline_and_reports(client):
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": "workflow@iisc.ac.in",
            "full_name": "Dr. Kavya Nair",
            "password": "WorkflowPass123!",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload 2 papers
    p1_bytes = make_sample_pdf_bytes(
        "IndicBERT Evaluation",
        [
            "IndicBERT pretrains a compact ALBERT architecture across 12 Indian languages "
            "using shared subword tokenization and achieves strong classification accuracy."
        ],
    )
    p2_bytes = make_sample_pdf_bytes(
        "Sangraha Pretraining Corpus",
        [
            "Sangraha curates 251 billion tokens of cleaned Indic web and OCR text "
            "across 22 Indian languages for LLM pretraining."
        ],
    )

    up1 = await client.post(
        "/api/papers/upload",
        headers=headers,
        files={"file": ("indicbert.pdf", p1_bytes, "application/pdf")},
        data={"title": "IndicBERT Paper", "language": "en-IN"},
    )
    up2 = await client.post(
        "/api/papers/upload",
        headers=headers,
        files={"file": ("sangraha.pdf", p2_bytes, "application/pdf")},
        data={"title": "Sangraha Paper", "language": "en-IN"},
    )
    assert up1.status_code == 201 and up2.status_code == 201
    p1_id = up1.json()["id"]
    p2_id = up2.json()["id"]
    s1 = await wait_for_paper_status(client, headers, p1_id)
    s2 = await wait_for_paper_status(client, headers, p2_id)
    assert s1["status"] == "completed" and s2["status"] == "completed"

    # 1. RAG Chat
    conv = await client.post(
        "/api/chat/conversations",
        headers=headers,
        json={"title": "Indic NLP Session", "paper_ids": [p1_id, p2_id]},
    )
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    with patch(
        "app.services.rag_service.sarvam_client.chat_json",
        new=AsyncMock(
            return_value={
                "answer": "IndicBERT uses a compact ALBERT model [Source 1], while Sangraha curates 251B tokens [Source 2].",
                "cited_source_indices": [1, 2],
                "follow_up_questions": ["How does Sangraha filter OCR noise?"],
            }
        ),
    ):
        chat_res = await client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers,
            json={"question": "Compare IndicBERT and Sangraha data scale."},
        )
    assert chat_res.status_code == 200
    msgs = chat_res.json()
    assert len(msgs) == 2
    assert len(msgs[1]["citations"]) >= 1
    assert msgs[1]["citations"][0]["page_number"] == 1

    # 2. Summarization
    with patch(
        "app.services.summary_service.sarvam_client.chat_json",
        new=AsyncMock(
            return_value={
                "concise_summary": "IndicBERT provides compact multilingual representations.",
                "detailed_summary": "Detailed analysis of IndicBERT architecture and tasks.",
                "objectives": ["Build compact Indic encoder"],
                "methodology": "ALBERT pretraining on IndicCorp.",
                "findings": ["Strong NLU accuracy with fewer parameters"],
                "limitations": ["Limited generative capacity"],
                "conclusions": "Effective parameter-efficient baseline.",
            }
        ),
    ):
        sum_res = await client.post(
            "/api/summaries/generate",
            headers=headers,
            json={"paper_id": p1_id, "detail_level": "detailed"},
        )
    assert sum_res.status_code == 201
    summary_id = sum_res.json()["id"]

    # 3. Comparison
    with patch(
        "app.services.comparison_service.sarvam_client.chat_json",
        new=AsyncMock(
            return_value={
                "title": "IndicBERT vs Sangraha",
                "synthesis": "IndicBERT focuses on compact encoder modeling while Sangraha scales data curation.",
                "comparison_matrix": [
                    {
                        "paper_id": p1_id,
                        "paper_title": "IndicBERT Paper",
                        "objectives": "Compact encoder",
                        "methodologies": "ALBERT",
                        "datasets": "IndicCorp",
                        "models": "IndicBERT",
                        "results": "Strong GLUE-style NLU",
                        "limitations": "Encoder-only",
                        "contributions": "Parameter efficiency",
                    },
                    {
                        "paper_id": p2_id,
                        "paper_title": "Sangraha Paper",
                        "objectives": "Large corpus curation",
                        "methodologies": "Deduplication & OCR",
                        "datasets": "251B tokens",
                        "models": "LLM Pretraining",
                        "results": "Broad language coverage",
                        "limitations": "High compute cost",
                        "contributions": "Open Indic corpus",
                    },
                ],
            }
        ),
    ):
        comp_res = await client.post(
            "/api/comparisons/generate",
            headers=headers,
            json={"paper_ids": [p1_id, p2_id]},
        )
    assert comp_res.status_code == 201
    comparison_id = comp_res.json()["id"]

    # 4. Research Gap Analysis
    with patch(
        "app.services.research_gap_service.sarvam_client.chat_json",
        new=AsyncMock(
            return_value={
                "title": "Indic NLP Gaps",
                "overview": "Cross-paper synthesis of corpus and encoder gaps.",
                "common_themes": ["Multilingual tokenization"],
                "existing_limitations": [
                    {"limitation": "OCR noise in low-resource scripts", "paper_title": "Sangraha Paper", "page_reference": "Page 1"}
                ],
                "conflicting_findings": [],
                "unexplored_directions": ["Dialectal code-mixing evaluation"],
                "research_opportunities": [
                    {"title": "OCR-robust tokenization", "rationale": "Reduces noisy subword splits", "proposed_approach": "Character-aware byte fallback"}
                ],
                "source_supported_claims": [
                    {"claim": "Sangraha spans 22 Indian languages", "paper_title": "Sangraha Paper", "page_reference": "Page 1"}
                ],
                "ai_suggestions": [
                    {"suggestion": "Evaluate dialectal robustness", "rationale": "Benchmarks focus on standard dialects", "confidence": "High"}
                ],
            }
        ),
    ):
        gap_res = await client.post(
            "/api/research-gaps/generate",
            headers=headers,
            json={"paper_ids": [p1_id, p2_id]},
        )
    assert gap_res.status_code == 201
    gap_id = gap_res.json()["id"]

    # 5. Translation & Audio (mocking Sarvam AsyncClient methods)
    mock_async_client = MagicMock()
    mock_async_client.text.translate = AsyncMock(
        return_value=SimpleNamespace(translated_text="इन्डिकबर्ट संक्षिप्त सारांश", source_language_code="en-IN")
    )
    mock_async_client.text_to_speech.convert = AsyncMock(
        return_value=SimpleNamespace(audios=[make_tiny_wav_base64()])
    )
    with patch("app.services.translation_service.sarvam_client.get_async_client", return_value=mock_async_client):
        tr_res = await client.post(
            "/api/translation/translate",
            headers=headers,
            json={
                "text": "IndicBERT concise summary",
                "source_language_code": "en-IN",
                "target_language_code": "hi-IN",
                "mode": "formal",
            },
        )
    assert tr_res.status_code == 200
    assert "इन्डिकबर्ट" in tr_res.json()["translated_text"]

    with patch("app.services.audio_service.sarvam_client.get_async_client", return_value=mock_async_client):
        aud_res = await client.post(
            "/api/audio/generate",
            headers=headers,
            json={"summary_id": summary_id, "language_code": "en-IN"},
        )
    assert aud_res.status_code == 201
    audio_id = aud_res.json()["id"]
    stream_res = await client.get(f"/api/audio/{audio_id}/stream", headers=headers)
    assert stream_res.status_code == 200
    assert stream_res.content[:4] == b"RIFF"

    # 6. PDF and DOCX Reports (real reportlab + python-docx generation)
    for rtype, sid in [("summary", summary_id), ("comparison", comparison_id), ("research_gaps", gap_id)]:
        for fmt in ["pdf", "docx"]:
            rep = await client.post(
                "/api/reports/generate",
                headers=headers,
                json={"report_type": rtype, "source_id": sid, "file_format": fmt},
            )
            assert rep.status_code == 201
            rep_id = rep.json()["id"]
            dl = await client.get(f"/api/reports/{rep_id}/download", headers=headers)
            assert dl.status_code == 200
            if fmt == "pdf":
                assert dl.content[:4] == b"%PDF"
            else:
                assert dl.content[:2] == b"PK"

    # 7. Dashboard stats reflect actual persisted records
    dash = await client.get("/api/dashboard/stats", headers=headers)
    assert dash.status_code == 200
    stats = dash.json()
    assert stats["total_papers"] == 2
    assert stats["processed_papers"] == 2
    assert stats["total_conversations"] == 1
    assert stats["total_summaries"] == 1
    assert stats["total_comparisons"] == 1
    assert stats["total_gap_analyses"] == 1
    assert stats["total_reports"] == 6
    assert stats["total_audio_files"] == 1
