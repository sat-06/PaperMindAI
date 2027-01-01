"""Academic PDF and DOCX report generation and download routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.media import ReportGenerateRequest, ReportResponse
from app.services.report_service import report_service
from app.services.storage_service import storage_service

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("", response_model=list[ReportResponse])
async def list_reports(
    limit: int | None = Query(
        default=None,
        ge=1,
        le=100,
        description="Maximum number of reports to return (1-100). Omit for the full collection.",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Number of reports to skip before returning results.",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await report_service.list_reports(
        db,
        current_user.id,
        limit=limit,
        offset=offset,
    )
    return [ReportResponse.model_validate(r) for r in rows]


@router.post(
    "/generate",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_report(
    payload: ReportGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = await report_service.generate_report(
        db=db,
        user=current_user,
        report_type=payload.report_type,
        source_id=payload.source_id,
        file_format=payload.file_format,
        title=payload.title,
    )
    return ReportResponse.model_validate(report)


@router.get("/{report_id}/download")
async def download_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = await report_service.get_report(db, current_user.id, report_id)
    file_path = storage_service.get_existing_path(report.storage_key)
    ext = report.file_format
    mime = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if ext == "docx"
        else "application/pdf"
    )
    return FileResponse(
        path=file_path,
        media_type=mime,
        filename=f"PaperMindAI_{report.report_type}_{report.id[:8]}.{ext}",
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await report_service.delete_report(db, current_user.id, report_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
