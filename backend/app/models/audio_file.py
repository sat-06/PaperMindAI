"""AudioFile ORM model for synthesized audio summaries."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class AudioFile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "audio_files"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    summary_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("summaries.id", ondelete="SET NULL"), index=True, nullable=True
    )
    paper_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_papers.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    language_code: Mapped[str] = mapped_column(String(20), nullable=False)
    speaker: Mapped[str] = mapped_column(String(80), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(60), default="audio/wav", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="audio_files")
    summary = relationship("Summary", back_populates="audio_files")

    __table_args__ = (Index("ix_audio_files_user_created", "user_id", "created_at"),)
