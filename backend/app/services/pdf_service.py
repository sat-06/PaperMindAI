"""Memory-safe PDF streaming validation and page-by-page text extraction."""

from __future__ import annotations

import asyncio
import gc
import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.utils.chunking import clean_extracted_text
from app.utils.memory_monitor import memory_monitor
from app.utils.validators import validate_pdf_header

logger = logging.getLogger(__name__)


@dataclass
class PdfExtractionResult:
    page_count: int
    pages: list[tuple[int, str]]
    is_scanned: bool
    title_hint: str | None
    authors_hint: str | None


class PdfService:
    """Streams PDF uploads to bounded temp files and extracts text page-by-page."""

    async def stream_upload_to_temp(self, upload_file: UploadFile) -> tuple[Path, int]:
        """Stream an UploadFile to a temporary file while enforcing MAX_DOCUMENT_SIZE_MB."""
        settings = get_settings()
        max_bytes = settings.max_document_size_bytes

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp_path = Path(tmp.name)
        total_bytes = 0

        try:
            while True:
                chunk = await upload_file.read(262_144)  # 256 KB streaming chunks
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {settings.MAX_DOCUMENT_SIZE_MB} MB.",
                    )
                tmp.write(chunk)
            tmp.close()

            if total_bytes == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded PDF file is empty.",
                )

            validate_pdf_header(tmp_path)
            return tmp_path, total_bytes
        except Exception:
            tmp.close()
            tmp_path.unlink(missing_ok=True)
            raise

    def extract_text_sync(self, pdf_path: Path) -> PdfExtractionResult:
        """Extract text page-by-page with strict page limits and periodic GC."""
        from pypdf import PdfReader

        settings = get_settings()
        memory_monitor.check_memory_budget("pdf_extraction")

        with memory_monitor.track("pdf"):
            reader: PdfReader | None = None
            try:
                with open(pdf_path, "rb") as fh:
                    try:
                        reader = PdfReader(fh)
                    except Exception as exc:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Unable to parse PDF file: {exc}",
                        ) from exc

                    page_count = len(reader.pages)
                    if page_count == 0:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="PDF contains zero pages.",
                        )
                    if page_count > settings.MAX_PDF_PAGES:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                f"PDF has {page_count} pages, exceeding the memory-safe limit of "
                                f"{settings.MAX_PDF_PAGES} pages."
                            ),
                        )

                    metadata = reader.metadata
                    title_hint = (
                        str(metadata.title).strip() if metadata and metadata.title else None
                    )
                    authors_hint = (
                        str(metadata.author).strip() if metadata and metadata.author else None
                    )

                    pages: list[tuple[int, str]] = []
                    non_empty_chars = 0

                    for idx in range(page_count):
                        page = reader.pages[idx]
                        raw = page.extract_text() or ""
                        del page
                        cleaned = clean_extracted_text(raw)
                        del raw
                        non_empty_chars += len(cleaned)
                        pages.append((idx + 1, cleaned))
                        if (idx + 1) % 10 == 0:
                            gc.collect()
            finally:
                if reader is not None:
                    del reader
                gc.collect()

            # Heuristic: fewer than 40 chars per page on average indicates scanned PDF
            avg_chars_per_page = non_empty_chars / max(1, page_count)
            is_scanned = avg_chars_per_page < 40

            return PdfExtractionResult(
                page_count=page_count,
                pages=pages,
                is_scanned=is_scanned,
                title_hint=title_hint or None,
                authors_hint=authors_hint or None,
            )

    async def extract_text(self, pdf_path: Path) -> PdfExtractionResult:
        return await asyncio.to_thread(self.extract_text_sync, pdf_path)


pdf_service = PdfService()
