"""Audio summary generation service using Sarvam Bulbul TTS and object storage."""

from __future__ import annotations

import base64
import io
import logging
import uuid
import wave

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.audio_file import AudioFile
from app.models.user import User
from app.services.sarvam_client import sarvam_client
from app.services.storage_service import storage_service
from app.services.summary_service import summary_service
from app.services.translation_service import translation_service
from app.utils.validators import SUPPORTED_TTS_LANGUAGES

logger = logging.getLogger(__name__)


def _split_tts_chunks(text: str, max_chars: int = 450) -> list[str]:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            split_at = max(
                text.rfind(". ", start + max_chars // 2, end),
                text.rfind(" ", start + max_chars // 2, end),
            )
            if split_at > start:
                end = split_at + 1
        part = text[start:end].strip()
        if part:
            chunks.append(part)
        start = end
    return chunks[:8]  # Cap at ~3600 chars (~3-4 minutes audio) to bound memory and latency


def _concat_wav_segments(wav_segments: list[bytes]) -> bytes:
    """Concatenate multiple WAV payloads cleanly using Python's stdlib wave module."""
    if len(wav_segments) == 1:
        return wav_segments[0]

    out_buf = io.BytesIO()
    with wave.open(out_buf, "wb") as out_wav:
        params_set = False
        for seg in wav_segments:
            with wave.open(io.BytesIO(seg), "rb") as in_wav:
                if not params_set:
                    out_wav.setparams(in_wav.getparams())
                    params_set = True
                out_wav.writeframes(in_wav.readframes(in_wav.getnframes()))
    return out_buf.getvalue()


class AudioService:
    async def generate_audio_summary(
        self,
        db: AsyncSession,
        user: User,
        summary_id: str,
        language_code: str = "en-IN",
        speaker: str | None = None,
        pace: float = 1.0,
    ) -> AudioFile:
        lang_meta = SUPPORTED_TTS_LANGUAGES.get(language_code)
        if lang_meta is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported TTS language '{language_code}'. "
                    f"Supported: {', '.join(SUPPORTED_TTS_LANGUAGES.keys())}"
                ),
            )

        summary, paper_title = await summary_service.get_summary(db, user.id, summary_id)
        narration_text = f"{paper_title}. {summary.concise_summary}"
        if summary.findings:
            narration_text += " Key findings: " + "; ".join(summary.findings[:4]) + "."

        # Translate narration if target language is not English
        if language_code != "en-IN":
            narration_text, _, _ = await translation_service.translate_text(
                text=narration_text,
                source_language_code="en-IN",
                target_language_code=language_code,
                mode="formal",
            )

        chosen_speaker = speaker or str(lang_meta["default_speaker"])
        settings = get_settings()
        client = sarvam_client.get_async_client()

        segments = _split_tts_chunks(narration_text, max_chars=450)
        wav_chunks: list[bytes] = []

        try:
            for seg in segments:
                resp = await client.text_to_speech.convert(
                    text=seg,
                    language_code=language_code,
                    speaker=chosen_speaker,
                    pace=pace,
                    model=settings.SARVAM_TTS_MODEL,
                    output_audio_codec="wav",
                    request_options={"max_retries": 2},
                )
                if not resp.audios:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Sarvam TTS returned no audio data.",
                    )
                wav_chunks.append(base64.b64decode(resp.audios[0]))
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Sarvam TTS failed")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Sarvam TTS failed: {exc}",
            ) from exc

        combined_wav = _concat_wav_segments(wav_chunks)
        audio_id = str(uuid.uuid4())
        storage_key = f"users/{user.id}/audio/{audio_id}.wav"
        await storage_service.upload_bytes(storage_key, combined_wav, "audio/wav")

        record = AudioFile(
            id=audio_id,
            user_id=user.id,
            summary_id=summary.id,
            paper_id=summary.paper_id,
            title=f"{paper_title[:180]} ({lang_meta['name']})",
            language_code=language_code,
            speaker=chosen_speaker,
            storage_key=storage_key,
            mime_type="audio/wav",
            file_size_bytes=len(combined_wav),
            status="completed",
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    async def list_audio_files(self, db: AsyncSession, user_id: str) -> list[AudioFile]:
        rows = (
            await db.execute(
                select(AudioFile)
                .where(AudioFile.user_id == user_id)
                .order_by(AudioFile.created_at.desc())
            )
        ).scalars().all()
        return list(rows)

    async def get_audio_file(
        self, db: AsyncSession, user_id: str, audio_id: str
    ) -> AudioFile:
        row = (
            await db.execute(
                select(AudioFile).where(AudioFile.id == audio_id, AudioFile.user_id == user_id)
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Audio file not found.")
        return row

    async def delete_audio_file(
        self, db: AsyncSession, user_id: str, audio_id: str
    ) -> None:
        audio = await self.get_audio_file(db, user_id, audio_id)
        key = audio.storage_key
        await db.delete(audio)
        await db.commit()
        await storage_service.delete_object(key)


audio_service = AudioService()
