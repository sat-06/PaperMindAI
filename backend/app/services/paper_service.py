"""Research paper ingestion, storage, chunking, embedding, and lifecycle service."""

from __future__ import annotations

import asyncio
import gc
import logging
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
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

_ACTIVE_STATUSES = {"pending", "processing", "queued"}
_ALLOWED_SORT_COLUMNS = {
    "created_at": ResearchPaper.created_at,
    "updated_at": ResearchPaper.updated_at,
    "title": ResearchPaper.title,
    "page_count": ResearchPaper.page_count,
    "file_size_bytes": ResearchPaper.file_size_bytes,
}


class PaperService:
    """Coordinates memory-safe PDF ingestion, background indexing, and lifecycle management."""

    def __init__(self) -> None:
        self._background_tasks: set[asyncio.Task[None]] = set()
        self._active_paper_ids: set[str] = set()

    def _schedule_background_processing(
        self,
        *,
        paper_id: str,
        job_id: str,
        user_id: str,
        use_ocr_if_scanned: bool,
        force_ocr: bool,
        ocr_content_type: str,
    ) -> None:
        """Schedule background PDF processing without blocking the HTTP response."""
        self._active_paper_ids.add(paper_id)
        task = asyncio.create_task(
            self._run_background_processing(
                paper_id=paper_id,
                job_id=job_id,
                user_id=user_id,
                use_ocr_if_scanned=use_ocr_if_scanned,
                force_ocr=force_ocr,
                ocr_content_type=ocr_content_type,
            ),
            name=f"paper-process-{paper_id}",
        )
        self._background_tasks.add(task)

        def _on_done(completed_task: asyncio.Task[None]) -> None:
            self._background_tasks.discard(completed_task)
            if not completed_task.cancelled():
                exc = completed_task.exception()
                if exc is not None:
                    logger.error(
                        "Unhandled exception in background task for paper %s: %s",
                        paper_id,
                        exc,
                        exc_info=exc,
                    )

        task.add_done_callback(_on_done)

    async def wait_for_background_tasks(self, timeout: float | None = None) -> None:
        """Await currently scheduled background processing tasks (used in shutdown/tests)."""
        if not self._background_tasks:
            return
        tasks = list(self._background_tasks)
        if timeout is not None:
            await asyncio.wait(tasks, timeout=timeout)
        else:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def cancel_background_tasks(self) -> None:
        """Cancel pending background tasks on application shutdown."""
        if not self._background_tasks:
            return
        tasks = list(self._background_tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._background_tasks.clear()
        self._active_paper_ids.clear()

    async def recover_stale_jobs(self) -> int:
        """Mark interrupted pending/processing papers & jobs from a prior process as failed."""
        message = (
            "Processing was interrupted by a server restart. "
            "Please click Reprocess to run indexing again."
        )
        async with AsyncSessionLocal() as db:
            stale_papers = (
                await db.execute(
                    select(ResearchPaper.id).where(
                        ResearchPaper.status.in_(["pending", "processing"])
                    )
                )
            ).scalars().all()
            stale_ids = [pid for pid in stale_papers if pid not in self._active_paper_ids]
            if not stale_ids:
                return 0

            await db.execute(
                update(ResearchPaper)
                .where(ResearchPaper.id.in_(stale_ids))
                .values(status="failed", error_message=message)
            )
            await db.execute(
                update(ProcessingJob)
                .where(
                    ProcessingJob.paper_id.in_(stale_ids),
                    ProcessingJob.status.in_(["queued", "processing"]),
                )
                .values(status="failed", error_message=message)
            )
            await db.commit()
            logger.warning("Recovered %d interrupted paper processing job(s).", len(stale_ids))
            return len(stale_ids)

    async def _is_paper_actively_processing(
        self, db: AsyncSession, paper: ResearchPaper
    ) -> bool:
        if paper.id in self._active_paper_ids:
            return True
        if paper.status in _ACTIVE_STATUSES:
            return True
        active_job = (
            await db.execute(
                select(ProcessingJob.id)
                .where(
                    ProcessingJob.paper_id == paper.id,
                    ProcessingJob.status.in_(["queued", "processing"]),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        return active_job is not None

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
        """Validate & save PDF upload, persist paper/job records, and queue async processing."""
        memory_monitor.check_memory_budget("paper_upload")

        safe_name = validate_pdf_upload(file.filename, file.content_type)
        tmp_path, size_bytes = await pdf_service.stream_upload_to_temp(file)

        paper_id = str(uuid.uuid4())
        unique_filename = f"{paper_id}_{safe_name}"
        storage_key = f"papers/{user.id}/{unique_filename}"
        saved_to_disk = False
        db_committed = False

        try:
            await storage_service.save_file(storage_key, tmp_path)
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
                status="pending",
            )
            job = ProcessingJob(
                user_id=user.id,
                paper_id=paper_id,
                job_type="pdf_ingest",
                status="queued",
                progress_pct=5,
            )
            db.add(paper)
            db.add(job)
            await db.commit()
            db_committed = True

            await db.refresh(paper)
            await db.refresh(job)

            self._schedule_background_processing(
                paper_id=paper.id,
                job_id=job.id,
                user_id=user.id,
                use_ocr_if_scanned=use_ocr_if_scanned,
                force_ocr=False,
                ocr_content_type="printed",
            )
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
                detail="Paper upload failed due to an internal error.",
            ) from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    async def _run_background_processing(
        self,
        *,
        paper_id: str,
        job_id: str,
        user_id: str,
        use_ocr_if_scanned: bool,
        force_ocr: bool,
        ocr_content_type: str,
    ) -> None:
        """Execute PDF extraction, OCR, chunking, and ONNX indexing in an isolated DB session."""
        sem = get_processing_semaphore()
        try:
            async with sem:
                async with AsyncSessionLocal() as db:
                    try:
                        paper = (
                            await db.execute(
                                select(ResearchPaper).where(
                                    ResearchPaper.id == paper_id,
                                    ResearchPaper.user_id == user_id,
                                )
                            )
                        ).scalar_one_or_none()
                        job = (
                            await db.execute(
                                select(ProcessingJob).where(
                                    ProcessingJob.id == job_id,
                                    ProcessingJob.user_id == user_id,
                                )
                            )
                        ).scalar_one_or_none()

                        if paper is None or job is None:
                            logger.info(
                                "Skipping background processing; paper %s or job %s no longer exists.",
                                paper_id,
                                job_id,
                            )
                            return

                        paper.status = "processing"
                        paper.error_message = None
                        job.status = "processing"
                        job.progress_pct = 15
                        job.error_message = None
                        await db.commit()

                        pdf_path = storage_service.get_existing_path(paper.storage_key)
                        await self._process_local_pdf(
                            db=db,
                            user_id=user_id,
                            paper=paper,
                            job=job,
                            pdf_path=pdf_path,
                            use_ocr_if_scanned=use_ocr_if_scanned,
                            force_ocr=force_ocr,
                            ocr_content_type=ocr_content_type,
                        )
                    except HTTPException as exc:
                        err_msg = str(exc.detail)[:1500]
                        logger.warning(
                            "Paper processing failed for %s (job %s): %s",
                            paper_id,
                            job_id,
                            err_msg,
                        )
                        await self._mark_failed(db, paper_id, job_id, err_msg)
                    except Exception as exc:
                        err_msg = (str(exc) or exc.__class__.__name__)[:1500]
                        logger.exception(
                            "Unexpected error processing paper %s (job %s)",
                            paper_id,
                            job_id,
                        )
                        await self._mark_failed(db, paper_id, job_id, err_msg)
        except asyncio.CancelledError:
            logger.info("Background processing cancelled for paper %s", paper_id)
            raise
        finally:
            self._active_paper_ids.discard(paper_id)
            gc.collect()

    async def _mark_failed(
        self,
        db: AsyncSession,
        paper_id: str,
        job_id: str,
        error_message: str,
    ) -> None:
        """Roll back any failed transaction and persist failed status safely."""
        try:
            await db.rollback()
            await db.execute(
                update(ResearchPaper)
                .where(ResearchPaper.id == paper_id)
                .values(status="failed", error_message=error_message)
            )
            await db.execute(
                update(ProcessingJob)
                .where(ProcessingJob.id == job_id)
                .values(status="failed", error_message=error_message)
            )
            await db.commit()
        except Exception:
            logger.exception(
                "Failed to persist failed status for paper %s (job %s)", paper_id, job_id
            )

    async def _process_local_pdf(
        self,
        db: AsyncSession,
        user_id: str,
        paper: ResearchPaper,
        job: ProcessingJob,
        pdf_path: Path,
        use_ocr_if_scanned: bool = True,
        force_ocr: bool = False,
        ocr_content_type: str = "printed",
    ) -> None:
        extraction = await pdf_service.extract_text(pdf_path)
        paper.page_count = extraction.page_count
        paper.is_scanned = extraction.is_scanned
        if not paper.authors and extraction.authors_hint:
            paper.authors = extraction.authors_hint[:500]
        default_title = Path(paper.original_filename).stem.replace("_", " ").strip()[:400]
        if extraction.title_hint and paper.title == default_title:
            paper.title = extraction.title_hint[:400]

        job.total_pages = extraction.page_count
        job.pages_processed = extraction.page_count
        job.progress_pct = 35

        pages = extraction.pages
        is_scanned = extraction.is_scanned
        paper.extraction_method = "pypdf"
        del extraction
        gc.collect()
        await db.commit()

        if force_ocr or (is_scanned and use_ocr_if_scanned):
            job.job_type = "ocr"
            job.progress_pct = 45
            await db.commit()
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
                logger.warning(
                    "Auto-OCR fallback skipped for paper %s: %s", paper.id, ocr_exc.detail
                )

        chunks = chunk_pages(pages)
        del pages
        gc.collect()

        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "No extractable text found in PDF. If this is a scanned document, "
                    "configure SARVAM_API_KEY and run OCR."
                ),
            )

        if not paper.abstract:
            paper.abstract = chunks[0].content[:900]

        job.progress_pct = 60
        await db.commit()

        # Clear any old chunks atomically before inserting new ones in bounded groups
        await db.execute(delete(PaperChunk).where(PaperChunk.paper_id == paper.id))

        group_size = 32
        total_chunks = len(chunks)
        for start in range(0, total_chunks, group_size):
            chunk_group = chunks[start : start + group_size]
            sub_texts = [c.content for c in chunk_group]
            sub_vecs = await embedding_service.embed_texts(sub_texts)
            db.add_all(
                [
                    PaperChunk(
                        paper_id=paper.id,
                        user_id=user_id,
                        chunk_index=chunk.chunk_index,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        token_count=chunk.token_count,
                        embedding_bytes=vec.tobytes(),
                    )
                    for chunk, vec in zip(chunk_group, sub_vecs)
                ]
            )
            await db.flush()
            del sub_texts, sub_vecs, chunk_group

        del chunks
        gc.collect()

        paper.chunk_count = total_chunks
        paper.status = "completed"
        paper.error_message = None
        job.status = "completed"
        job.progress_pct = 100
        job.error_message = None
        await db.commit()

        await vector_service.invalidate_user_index(user_id)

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
        if await self._is_paper_actively_processing(db, paper):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This paper is already queued or currently being processed.",
            )

        storage_service.get_existing_path(paper.storage_key)
        memory_monitor.check_memory_budget("paper_reprocess")

        if language:
            paper.language = language

        self._active_paper_ids.add(paper.id)
        try:
            paper.status = "pending"
            paper.error_message = None
            job = ProcessingJob(
                user_id=user.id,
                paper_id=paper.id,
                job_type="ocr" if force_ocr else "reprocess",
                status="queued",
                progress_pct=5,
            )
            db.add(job)
            await db.commit()
            await db.refresh(paper)
            await db.refresh(job)
        except Exception:
            self._active_paper_ids.discard(paper.id)
            raise

        self._schedule_background_processing(
            paper_id=paper.id,
            job_id=job.id,
            user_id=user.id,
            use_ocr_if_scanned=True,
            force_ocr=force_ocr,
            ocr_content_type=content_type,
        )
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

    async def get_latest_job(
        self, db: AsyncSession, user_id: str, paper_id: str
    ) -> ProcessingJob | None:
        return (
            await db.execute(
                select(ProcessingJob)
                .where(
                    ProcessingJob.paper_id == paper_id,
                    ProcessingJob.user_id == user_id,
                )
                .order_by(ProcessingJob.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    async def get_user_job(
        self, db: AsyncSession, user_id: str, job_id: str
    ) -> ProcessingJob:
        job = (
            await db.execute(
                select(ProcessingJob).where(
                    ProcessingJob.id == job_id,
                    ProcessingJob.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Processing job not found.",
            )
        return job

    async def list_papers(
        self,
        db: AsyncSession,
        user_id: str,
        search: str | None = None,
        status_filter: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        limit: int | None = None,
        offset: int = 0,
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

        order_col = _ALLOWED_SORT_COLUMNS.get(sort_by, ResearchPaper.created_at)
        stmt = stmt.order_by(
            order_col.asc() if sort_dir == "asc" else order_col.desc(),
            ResearchPaper.id.asc(),
        )
        if offset:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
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
