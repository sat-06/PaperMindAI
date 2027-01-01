"""Research paper library upload, management, reprocessing, and download routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.paper import PaperChunk
from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.schemas.paper import (
    PaperChunkResponse,
    PaperDetailResponse,
    PaperResponse,
    PaperStatusResponse,
    PaperUpdateRequest,
    ProcessingJobResponse,
)
from app.services.paper_service import paper_service
from app.services.storage_service import storage_service

router = APIRouter(prefix="/api/papers", tags=["Research Library"])


@router.get("", response_model=list[PaperResponse])
async def list_papers(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=100,
        description="Maximum number of papers to return (1-100). Omit for the full collection.",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Number of papers to skip before returning results.",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    papers = await paper_service.list_papers(
        db=db,
        user_id=current_user.id,
        search=search,
        status_filter=status_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )
    return [PaperResponse.model_validate(p) for p in papers]


@router.post(
    "/upload",
    response_model=PaperDetailResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def upload_paper(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    authors: str | None = Form(default=None),
    publication_year: int | None = Form(default=None, ge=1900, le=2100),
    venue: str | None = Form(default=None),
    tags: str | None = Form(default=None),
    language: str = Form(default="en-IN"),
    use_ocr_if_scanned: bool = Form(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    paper, job = await paper_service.upload_and_process(
        db=db,
        user=current_user,
        file=file,
        title=title,
        authors=authors,
        publication_year=publication_year,
        venue=venue,
        tags=tag_list,
        language=language,
        use_ocr_if_scanned=use_ocr_if_scanned,
    )
    detail = PaperDetailResponse.model_validate(paper)
    detail.chunks_preview = []
    detail.latest_job = ProcessingJobResponse.model_validate(job)
    detail.download_url = f"/api/papers/{paper.id}/download"
    return detail


@router.get("/jobs/{job_id}", response_model=ProcessingJobResponse)
async def get_processing_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await paper_service.get_user_job(db, current_user.id, job_id)
    return ProcessingJobResponse.model_validate(job)


@router.get("/{paper_id}/status", response_model=PaperStatusResponse)
async def get_paper_status(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper = await paper_service.get_user_paper(db, current_user.id, paper_id)
    latest_job = await paper_service.get_latest_job(db, current_user.id, paper.id)
    return PaperStatusResponse(
        paper_id=paper.id,
        status=paper.status,
        error_message=paper.error_message,
        page_count=paper.page_count,
        chunk_count=paper.chunk_count,
        extraction_method=paper.extraction_method,
        is_scanned=paper.is_scanned,
        latest_job=ProcessingJobResponse.model_validate(latest_job) if latest_job else None,
    )


@router.get("/{paper_id}", response_model=PaperDetailResponse)
async def get_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper = await paper_service.get_user_paper(db, current_user.id, paper_id)
    chunks = list(
        (
            await db.execute(
                select(PaperChunk)
                .where(PaperChunk.paper_id == paper.id, PaperChunk.user_id == current_user.id)
                .order_by(PaperChunk.chunk_index.asc())
                .limit(8)
            )
        )
        .scalars()
        .all()
    )
    latest_job = (
        await db.execute(
            select(ProcessingJob)
            .where(ProcessingJob.paper_id == paper.id, ProcessingJob.user_id == current_user.id)
            .order_by(ProcessingJob.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    detail = PaperDetailResponse.model_validate(paper)
    detail.chunks_preview = [PaperChunkResponse.model_validate(c) for c in chunks]
    detail.latest_job = ProcessingJobResponse.model_validate(latest_job) if latest_job else None
    detail.download_url = f"/api/papers/{paper.id}/download"
    return detail


@router.patch("/{paper_id}", response_model=PaperResponse)
async def update_paper(
    paper_id: str,
    payload: PaperUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper = await paper_service.update_paper(db, current_user.id, paper_id, payload)
    return PaperResponse.model_validate(paper)


@router.post(
    "/{paper_id}/reprocess",
    response_model=PaperDetailResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def reprocess_paper(
    paper_id: str,
    force_ocr: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper, job = await paper_service.reprocess_paper(
        db=db, user=current_user, paper_id=paper_id, force_ocr=force_ocr
    )
    detail = PaperDetailResponse.model_validate(paper)
    detail.latest_job = ProcessingJobResponse.model_validate(job)
    return detail


@router.get("/{paper_id}/download")
async def download_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper = await paper_service.get_user_paper(db, current_user.id, paper_id)
    file_path = storage_service.get_existing_path(paper.storage_key)
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=paper.original_filename,
    )


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await paper_service.delete_paper(db, current_user.id, paper_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
