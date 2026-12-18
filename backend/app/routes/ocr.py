"""Sarvam Document AI OCR routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.media import LanguageOption, OcrProcessRequest
from app.schemas.paper import PaperDetailResponse, ProcessingJobResponse
from app.services.paper_service import paper_service
from app.utils.validators import SUPPORTED_DOC_AI_LANGUAGES

router = APIRouter(prefix="/api/ocr", tags=["OCR"])


@router.get("/languages", response_model=list[LanguageOption])
async def list_ocr_languages():
    return [LanguageOption(code=k, name=v) for k, v in SUPPORTED_DOC_AI_LANGUAGES.items()]


@router.post(
    "/process",
    response_model=PaperDetailResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def process_ocr(
    payload: OcrProcessRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    paper, job = await paper_service.reprocess_paper(
        db=db,
        user=current_user,
        paper_id=payload.paper_id,
        force_ocr=True,
        language=payload.language,
        content_type=payload.content_type,
    )
    detail = PaperDetailResponse.model_validate(paper)
    detail.latest_job = ProcessingJobResponse.model_validate(job)
    return detail
