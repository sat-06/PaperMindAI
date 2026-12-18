"""Research paper ingestion, storage, chunking, embedding, and lifecycle service."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import get_processing_semaphore
from app.models.paper import PaperChunk, ResearchPaper
from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.schemas.paper import PaperUpdateRequest
from app.services.embedding_service import embedding_service
from app.services.ocr_service import ocr_service
from app.services.pdf_service import pdf_service
from app.services.storage_service import storage_service
from app.services.vector_service import vector_service
from app.utils.chunking import chunk_pages
from app.utils.memory_monitor import memory_monitor
from app.utils.validators import validate_pdf_upload

logger = logging.getLogger(__name__)


class PaperService:
    """Coordinates memory-safe PDF ingestion, local disk storage, and chunk indexing."""

    async def upload_and_process(
        self,
        db: AsyncSession,
        user: User,
        file: UploadFile,
        title: str | None = None,
        authors: str | None = None,
        publication_year: int | None = None,
        venue: str | None = None,
        tags: list[str] | None = None,
        language: str = "en-IN",
        use_ocr_if_scanned: bool = True,
    ) -> tuple[ResearchPaper, ProcessingJob]:
        memory_monitor.check_memory_budget("paper_upload")

        safe_name = validate_pdf_upload(file.filename, file.content_type)
        tmp_path, size_bytes = await pdf_service.stream_upload_to_temp(file)

        paper_id = str(uuid.uuid4())
        unique_filename = f"{paper_id}_{safe_name}"
        storage_key = f"papers/{user.id}/{unique_filename}"
        saved_to_disk = False
        db_committed = False

        try:
            stored_path = await storage_service.save_file(storage_key, tmp_path)
            saved_to_disk = True

            paper = ResearchPaper(
                id=paper_id,
                user_id=user.id,
                title=(title or Path(safe_name).stem.replace("_", " ")).strip()[:400],
                authors=authors.strip() if authors else None,
                publication_year=publication_year,
                venue=venue.strip() if venue else None,
                tags=[t.strip() for t in (tags or []) if t.strip()],
                language=language,
                original_filename=safe_name,
                storage_key=storage_key,
                file_size_bytes=size_bytes,
                status="processing",
            )
            job = ProcessingJob(
                user_id=user.id,
                paper_id=paper_id,
                job_type="pdf_ingest",
                status="processing",
                progress_pct=10,
            )
            db.add(paper)
            db.add(job)
            await db.commit()
            db_committed = True

            await self._process_local_pdf(
                db=db,
                user=user,
                paper=paper,
                job=job,
                pdf_path=stored_path,
                use_ocr_if_scanned=use_ocr_if_scanned,
            )
            await db.refresh(paper)
            await db.refresh(job)
            return paper, job
        except HTTPException:
            if saved_to_disk and not db_committed:
                await storage_service.delete_file(storage_key)
            raise
        except Exception as exc:
            if saved_to_disk and not db_committed:
                await storage_service.delete_file(storage_key)
            logger.exception("Unexpected error uploading paper %s", paper_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Paper processing failed: {exc}",
            ) from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    async def _process_local_pdf(
        self,
        db: AsyncSession,
        user: User,
        paper: ResearchPaper,
        job: ProcessingJob,
        pdf_path: Path,
        use_ocr_if_scanned: bool = True,
        force_ocr: bool = False,
        ocr_content_type: str = "printed",
    ) -> None:
        sem = get_processing_semaphore()
        async with sem:
            try:
                extraction = await pdf_service.extract_text(pdf_path)
                paper.page_count = extraction.page_count
                paper.is_scanned = extraction.is_scanned
                if not paper.authors and extraction.authors_hint:
                    paper.authors = extraction.authors_hint[:500]
                if extraction.title_hint and paper.title == Path(paper.original_filename).stem.replace("_", " "):
                    paper.title = extraction.title_hint[:400]

                job.total_pages = extraction.page_count
                job.pages_processed = extraction.page_count
                job.progress_pct = 40

                pages = extraction.pages
                paper.extraction_method = "pypdf"

                if force_ocr or (extraction.is_scanned and use_ocr_if_scanned):
                    job.job_type = "ocr"
                    try:
                        ocr_pages, ext_job_id, ocr_count = await ocr_service.process_pdf_ocr(
                            pdf_path=pdf_path,
                            language=paper.language,
                            content_type=ocr_content_type,
                        )
                        if any(text.strip() for _, text in ocr_pages):
                            pages = ocr_pages
                            paper.extraction_method = "sarvam_doc_ai"
                            job.external_job_id = ext_job_id
                            job.pages_processed = ocr_count
                    except HTTPException as ocr_exc:
                        if force_ocr:
                            raise ocr_exc
                        logger.warning("Auto-OCR fallback skipped for paper %s: %s", paper.id, ocr_exc.detail)

                chunks = chunk_pages(pages)
                if not chunks:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=(
                            "No extractable text found in PDF. If this is a scanned document, "
                            "configure SARVAM_API_KEY and run OCR."
                        ),
                    )

                if not paper.abstract:
                    paper.abstract = chunks[0].content[:900]

                job.progress_pct = 65
                texts = [c.content for c in chunks]
                embeddings = await embedding_service.embed_texts(texts)

                await db.execute(delete(PaperChunk).where(PaperChunk.paper_id == paper.id))
                for chunk, vec in zip(chunks, embeddings):
                    db.add(
                        PaperChunk(
                            paper_id=paper.id,
                            user_id=user.id,
                            chunk_index=chunk.chunk_index,
                            page_number=chunk.page_number,
                            content=chunk.content,
                            token_count=chunk.token_count,
                            embedding_bytes=vec.tobytes(),
                        )
                    )

                paper.chunk_count = len(chunks)
                paper.status = "completed"
                paper.error_message = None
                job.status = "completed"
                job.progress_pct = 100
                job.error_message = None
                await db.commit()

                await vector_service.invalidate_user_index(user.id)
            except HTTPException as exc:
                paper.status = "failed"
                paper.error_message = str(exc.detail)
                job.status = "failed"
                job.error_message = str(exc.detail)
                await db.commit()
                raise
            except Exception as exc:
                paper.status = "failed"
                paper.error_message = str(exc)
                job.status = "failed"
                job.error_message = str(exc)
                await db.commit()
                raise

    async def reprocess_paper(
        self,
        db: AsyncSession,
        user: User,
        paper_id: str,
        force_ocr: bool = False,
        language: str | None = None,
        content_type: str = "printed",
    ) -> tuple[ResearchPaper, ProcessingJob]:
        paper = await self.get_user_paper(db, user.id, paper_id)
        if language:
            paper.language = language

        local_path = storage_service.get_existing_path(paper.storage_key)
        paper.status = "processing"
        paper.error_message = None
        job = ProcessingJob(
            user_id=user.id,
            paper_id=paper.id,
            job_type="ocr" if force_ocr else "reprocess",
            status="processing",
            progress_pct=15,
        )
        db.add(job)
        await db.commit()

        await self._process_local_pdf(
            db=db,
            user=user,
            paper=paper,
            job=job,
            pdf_path=local_path,
            use_ocr_if_scanned=True,
            force_ocr=force_ocr,
            ocr_content_type=content_type,
        )
        await db.refresh(paper)
        await db.refresh(job)
        return paper, job

    async def get_user_paper(
        self, db: AsyncSession, user_id: str, paper_id: str
    ) -> ResearchPaper:
        result = await db.execute(
            select(ResearchPaper).where(
                ResearchPaper.id == paper_id, ResearchPaper.user_id == user_id
            )
        )
        paper = result.scalar_one_or_none()
        if paper is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Research paper not found.",
            )
        return paper

    async def list_papers(
        self,
        db: AsyncSession,
        user_id: str,
        search: str | None = None,
        status_filter: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
    ) -> list[ResearchPaper]:
        stmt = select(ResearchPaper).where(ResearchPaper.user_id == user_id)
        if status_filter and status_filter != "all":
            stmt = stmt.where(ResearchPaper.status == status_filter)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                ResearchPaper.title.ilike(like)
                | ResearchPaper.authors.ilike(like)
                | ResearchPaper.abstract.ilike(like)
            )

        order_col = getattr(ResearchPaper, sort_by, ResearchPaper.created_at)
        stmt = stmt.order_by(order_col.asc() if sort_dir == "asc" else order_col.desc())
        return list((await db.execute(stmt)).scalars().all())

    async def update_paper(
        self, db: AsyncSession, user_id: str, paper_id: str, payload: PaperUpdateRequest
    ) -> ResearchPaper:
        paper = await self.get_user_paper(db, user_id, paper_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(paper, field, value)
        await db.commit()
        await db.refresh(paper)
        return paper

    async def delete_paper(self, db: AsyncSession, user_id: str, paper_id: str) -> None:
        paper = await self.get_user_paper(db, user_id, paper_id)
        storage_key = paper.storage_key
        await db.delete(paper)
        await db.commit()
        await storage_service.delete_file(storage_key)
        await vector_service.invalidate_user_index(user_id)


paper_service = PaperService()
