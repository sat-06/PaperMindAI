"""Audio summary generation, playback, and download routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.media import AudioFileResponse, AudioGenerateRequest, LanguageOption
from app.services.audio_service import audio_service
from app.services.storage_service import storage_service
from app.utils.validators import SUPPORTED_TTS_LANGUAGES

router = APIRouter(prefix="/api/audio", tags=["Audio Summaries"])


@router.get("/languages", response_model=list[LanguageOption])
async def list_audio_languages():
    return [
        LanguageOption(
            code=code,
            name=str(meta["name"]),
            default_speaker=str(meta["default_speaker"]),
        )
        for code, meta in SUPPORTED_TTS_LANGUAGES.items()
    ]


@router.get("", response_model=list[AudioFileResponse])
async def list_audio(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await audio_service.list_audio_files(db, current_user.id)
    return [AudioFileResponse.model_validate(a) for a in rows]


@router.post(
    "/generate",
    response_model=AudioFileResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_audio(
    payload: AudioGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    audio = await audio_service.generate_audio_summary(
        db=db,
        user=current_user,
        summary_id=payload.summary_id,
        language_code=payload.language_code,
        speaker=payload.speaker,
        pace=payload.pace,
    )
    return AudioFileResponse.model_validate(audio)


@router.get("/{audio_id}/stream")
async def stream_audio(
    audio_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    audio = await audio_service.get_audio_file(db, current_user.id, audio_id)
    file_path = storage_service.get_existing_path(audio.storage_key)
    return FileResponse(path=file_path, media_type=audio.mime_type or "audio/wav")


@router.get("/{audio_id}/download")
async def download_audio(
    audio_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    audio = await audio_service.get_audio_file(db, current_user.id, audio_id)
    file_path = storage_service.get_existing_path(audio.storage_key)
    return FileResponse(
        path=file_path,
        media_type=audio.mime_type or "audio/wav",
        filename=f"summary_{audio.id}.wav",
    )


@router.delete("/{audio_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_audio(
    audio_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await audio_service.delete_audio_file(db, current_user.id, audio_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
