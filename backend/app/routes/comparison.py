"""Multi-paper comparison routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.analysis import ComparisonResponse, GenerateComparisonRequest
from app.services.comparison_service import comparison_service

router = APIRouter(prefix="/api/comparisons", tags=["Paper Comparison"])


@router.get("", response_model=list[ComparisonResponse])
async def list_comparisons(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = await comparison_service.list_comparisons(db, current_user.id)
    return [ComparisonResponse.model_validate(c) for c in items]


@router.post(
    "/generate",
    response_model=ComparisonResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_comparison(
    payload: GenerateComparisonRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    comp = await comparison_service.generate_comparison(
        db=db,
        user=current_user,
        paper_ids=payload.paper_ids,
        title=payload.title,
    )
    return ComparisonResponse.model_validate(comp)


@router.get("/{comparison_id}", response_model=ComparisonResponse)
async def get_comparison(
    comparison_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    comp = await comparison_service.get_comparison(db, current_user.id, comparison_id)
    return ComparisonResponse.model_validate(comp)


@router.delete("/{comparison_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comparison(
    comparison_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await comparison_service.delete_comparison(db, current_user.id, comparison_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
