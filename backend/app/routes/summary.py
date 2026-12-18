"""Paper summarization routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.analysis import GenerateSummaryRequest, SummaryResponse
from app.services.paper_service import paper_service
from app.services.summary_service import summary_service

router = APIRouter(prefix="/api/summaries", tags=["Summarization"])


@router.get("", response_model=list[SummaryResponse])
async def list_summaries(
    paper_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await summary_service.list_summaries(db, current_user.id, paper_id=paper_id)
    out = []
    for summary, paper_title in rows:
        item = SummaryResponse.model_validate(summary)
        item.paper_title = paper_title
        out.append(item)
    return out


@router.post(
    "/generate",
    response_model=SummaryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_summary(
    payload: GenerateSummaryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    summary = await summary_service.generate_summary(
        db=db,
        user=current_user,
        paper_id=payload.paper_id,
        detail_level=payload.detail_level,
    )
    paper = await paper_service.get_user_paper(db, current_user.id, summary.paper_id)
    item = SummaryResponse.model_validate(summary)
    item.paper_title = paper.title
    return item


@router.get("/{summary_id}", response_model=SummaryResponse)
async def get_summary(
    summary_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    summary, paper_title = await summary_service.get_summary(db, current_user.id, summary_id)
    item = SummaryResponse.model_validate(summary)
    item.paper_title = paper_title
    return item


@router.delete("/{summary_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_summary(
    summary_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await summary_service.delete_summary(db, current_user.id, summary_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
