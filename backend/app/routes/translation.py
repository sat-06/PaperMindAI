"""Indic language translation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.media import LanguageOption, TranslationRequest, TranslationResponse
from app.services.translation_service import translation_service
from app.utils.validators import SUPPORTED_TRANSLATION_LANGUAGES

router = APIRouter(prefix="/api/translation", tags=["Translation"])


@router.get("/languages", response_model=list[LanguageOption])
async def list_translation_languages():
    return [LanguageOption(code=k, name=v) for k, v in SUPPORTED_TRANSLATION_LANGUAGES.items()]


@router.post(
    "/translate",
    response_model=TranslationResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def translate_content(
    payload: TranslationRequest,
    current_user: User = Depends(get_current_user),
):
    translated, detected_src, chunk_count = await translation_service.translate_text(
        text=payload.text,
        source_language_code=payload.source_language_code,
        target_language_code=payload.target_language_code,
        mode=payload.mode,
    )
    return TranslationResponse(
        source_language_code=detected_src,
        target_language_code=payload.target_language_code,
        translated_text=translated,
        chunks_processed=chunk_count,
    )
