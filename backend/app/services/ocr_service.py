"""Sarvam Document AI OCR service for scanned academic PDFs."""

from __future__ import annotations

import asyncio
import gc
import logging
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.services.sarvam_client import sarvam_client
from app.utils.chunking import clean_extracted_text
from app.utils.memory_monitor import memory_monitor

logger = logging.getLogger(__name__)


class OcrService:
    """Runs bounded, sequential OCR via Sarvam Document AI (/doc-ai/v1)."""

    def _slice_pdf_if_needed(self, source_pdf: Path, max_pages: int) -> tuple[Path, int, bool]:
        """Return a PDF capped at max_pages to stay within OCR & memory limits."""
        from pypdf import PdfReader, PdfWriter

        reader: PdfReader | None = None
        writer: PdfWriter | None = None
        try:
            with open(source_pdf, "rb") as fh:
                reader = PdfReader(fh)
                total = len(reader.pages)
                if total <= max_pages:
                    return source_pdf, total, False

                writer = PdfWriter()
                for i in range(max_pages):
                    writer.add_page(reader.pages[i])

                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
                tmp_path = Path(tmp.name)
                tmp.close()
                with open(tmp_path, "wb") as f:
                    writer.write(f)
                return tmp_path, max_pages, True
        finally:
            if writer is not None:
                del writer
            if reader is not None:
                del reader
            gc.collect()

    def run_doc_ai_sync(
        self,
        pdf_path: Path,
        language: str = "en-IN",
        content_type: str = "printed",
    ) -> tuple[list[tuple[int, str]], str, int]:
        """Submit PDF to Sarvam Doc AI, poll until complete, and return page text."""
        settings = get_settings()
        memory_monitor.check_memory_budget("sarvam_ocr")

        sliced_path: Path | None = None
        was_sliced = False
        try:
            with memory_monitor.track("ocr"):
                target_path, page_limit, was_sliced = self._slice_pdf_if_needed(
                    pdf_path, settings.MAX_OCR_PAGES
                )
                if was_sliced:
                    sliced_path = target_path

                client = sarvam_client.get_sync_client()
                with open(target_path, "rb") as f:
                    start_resp = client.doc_ai.parse(
                        file=[("document.pdf", f, "application/pdf")],
                        language=language,
                        output_format="json",
                        content_type=content_type,
                    )

                job_id = start_resp.job_id
                deadline = time.monotonic() + float(max(settings.SARVAM_TIMEOUT_SECONDS, 90))
                terminal_states = {"completed", "partially_completed", "failed", "rejected"}
                current_status = start_resp.status

                while current_status not in terminal_states:
                    if time.monotonic() > deadline:
                        raise HTTPException(
                            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                            detail="Sarvam Document AI OCR job timed out.",
                        )
                    time.sleep(2.5)
                    status_resp = client.doc_ai.get_status(job_id)
                    current_status = status_resp.status

                if current_status in {"failed", "rejected"}:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Sarvam Document AI OCR job {current_status}.",
                    )

                results = client.doc_ai.get_results(job_id, format="json")
                pages_output: list[tuple[int, str]] = []
                documents = getattr(results, "documents", None) or []
                for doc in documents:
                    for page in doc.pages or []:
                        pnum = page.page_num or (len(pages_output) + 1)
                        blocks = sorted(
                            page.blocks or [],
                            key=lambda b: (b.reading_order if b.reading_order is not None else 0),
                        )
                        combined = "\n".join(
                            b.text.strip() for b in blocks if b.text and b.text.strip()
                        )
                        pages_output.append((pnum, clean_extracted_text(combined)))

                return pages_output, job_id, page_limit
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Sarvam Doc AI OCR failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Sarvam Document AI OCR failed: {exc}",
            ) from exc
        finally:
            if sliced_path is not None:
                sliced_path.unlink(missing_ok=True)

    async def process_pdf_ocr(
        self,
        pdf_path: Path,
        language: str = "en-IN",
        content_type: str = "printed",
    ) -> tuple[list[tuple[int, str]], str, int]:
        return await asyncio.to_thread(
            self.run_doc_ai_sync, pdf_path, language, content_type
        )


ocr_service = OcrService()
