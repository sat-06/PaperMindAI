"""Sarvam AI SDK client wrapper for Chat, Translation, TTS, and Doc AI."""

from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException, status

from app.core.config import get_settings

if TYPE_CHECKING:
    from sarvamai import AsyncSarvamAI, SarvamAI

logger = logging.getLogger(__name__)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


class SarvamServiceClient:
    """Thin, validated wrapper around the official sarvamai Python SDK."""

    def _require_api_key(self) -> str:
        key = get_settings().SARVAM_API_KEY.strip()
        if not key or key == "your_sarvam_api_key_here":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SARVAM_API_KEY is not configured on the server.",
            )
        return key

    def get_sync_client(self) -> SarvamAI:
        from sarvamai import SarvamAI

        settings = get_settings()
        return SarvamAI(
            api_subscription_key=self._require_api_key(),
            timeout=float(settings.SARVAM_TIMEOUT_SECONDS),
        )

    def get_async_client(self) -> AsyncSarvamAI:
        from sarvamai import AsyncSarvamAI

        settings = get_settings()
        return AsyncSarvamAI(
            api_subscription_key=self._require_api_key(),
            timeout=float(settings.SARVAM_TIMEOUT_SECONDS),
        )

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 1800,
    ) -> str:
        """Invoke Sarvam chat completions and return text content."""
        settings = get_settings()
        client = self.get_async_client()
        try:
            response = await client.chat.completions(
                model=settings.SARVAM_CHAT_MODEL,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                request_options={"max_retries": 2},
            )
            content = response.choices[0].message.content or ""
            return content.strip()
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Sarvam chat completion error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Sarvam AI chat request failed: {exc}",
            ) from exc


    async def chat_json(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.15,
        max_tokens: int = 2200,
    ) -> dict[str, Any]:
        """Request structured JSON output from Sarvam chat completions."""
        settings = get_settings()
        client = self.get_async_client()

        try:
            response = await client.chat.completions(
                model=settings.SARVAM_CHAT_MODEL,
                messages=messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
                request_options={"max_retries": 2},
            )

            raw = response.choices[0].message.content or ""

            if not raw.strip():
                raise ValueError("Sarvam returned an empty JSON response.")

            return self.parse_json_response(raw)

        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Sarvam structured response error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Sarvam AI failed to generate a valid structured response.",
            ) from exc


    @staticmethod
    def parse_json_response(raw_text: str) -> dict[str, Any]:
        """Extract and parse a JSON object from an LLM response."""
        text = raw_text.strip()
        match = _JSON_BLOCK_RE.search(text)
        if match:
            text = match.group(1).strip()

        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Sarvam AI returned a malformed structured response.",
        )


sarvam_client = SarvamServiceClient()
