"""Research gap analysis routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.analysis import GenerateResearchGapRequest, ResearchGapResponse
from app.services.research_gap_service import research_gap_service

router = APIRouter(prefix="/api/research-gaps", tags=["Research Gap Analysis"])


@router.get("", response_model=list[ResearchGapResponse])
async def list_analyses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await research_gap_service.list_analyses(db, current_user.id)
    return [ResearchGapResponse.model_validate(r) for r in rows]


@router.post(
    "/generate",
    response_model=ResearchGapResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_analysis(
    payload: GenerateResearchGapRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    analysis = await research_gap_service.analyze_gaps(
        db=db,
        user=current_user,
        paper_ids=payload.paper_ids,
        title=payload.title,
    )
    return ResearchGapResponse.model_validate(analysis)


@router.get("/{analysis_id}", response_model=ResearchGapResponse)
async def get_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await research_gap_service.get_analysis(db, current_user.id, analysis_id)
    return ResearchGapResponse.model_validate(row)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await research_gap_service.delete_analysis(db, current_user.id, analysis_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
