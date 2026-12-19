"""Indic language translation service backed by Sarvam Text Translate API."""

from __future__ import annotations

import logging

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.services.sarvam_client import sarvam_client
from app.utils.validators import SUPPORTED_TRANSLATION_LANGUAGES

logger = logging.getLogger(__name__)


def _split_translation_chunks(text: str, max_chars: int = 900) -> list[str]:
    """Split text along paragraph/sentence boundaries for bounded API calls."""
    text = text.strip()
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            split_at = max(
                text.rfind("\n", start + max_chars // 2, end),
                text.rfind(". ", start + max_chars // 2, end),
                text.rfind(" ", start + max_chars // 2, end),
            )
            if split_at > start:
                end = split_at + 1
        part = text[start:end].strip()
        if part:
            chunks.append(part)
        start = end
    return chunks


class TranslationService:
    async def translate_text(
        self,
        text: str,
        source_language_code: str,
        target_language_code: str,
        mode: str = "formal",
    ) -> tuple[str, str, int]:
        if target_language_code not in SUPPORTED_TRANSLATION_LANGUAGES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported target language: {target_language_code}",
            )
        if (
            source_language_code not in {"auto", "en-IN"}
            and source_language_code not in SUPPORTED_TRANSLATION_LANGUAGES
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported source language: {source_language_code}",
            )

        settings = get_settings()
        client = sarvam_client.get_async_client()
        segments = _split_translation_chunks(text, max_chars=900)
        translated_parts: list[str] = []
        detected_source = source_language_code

        try:
            for seg in segments:
                resp = await client.text.translate(
                    input=seg,
                    source_language_code=source_language_code,
                    target_language_code=target_language_code,
                    mode=mode,
                    model=settings.SARVAM_TRANSLATE_MODEL,
                    request_options={"max_retries": 2},
                )
                translated_parts.append(resp.translated_text.strip())
                if getattr(resp, "source_language_code", None):
                    detected_source = resp.source_language_code
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Sarvam translation failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Sarvam translation failed: {exc}",
            ) from exc

        return "\n".join(translated_parts), detected_source, len(segments)


translation_service = TranslationService()
