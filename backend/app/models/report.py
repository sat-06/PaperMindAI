"""GeneratedReport, AudioFile, and ProcessingJob ORM models."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class GeneratedReport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generated_reports"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    report_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # summary | comparison | research_gaps
    file_format: Mapped[str] = mapped_column(String(10), nullable=False)  # pdf | docx
    source_id: Mapped[str] = mapped_column(String(36), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user = relationship("User", back_populates="reports")

    __table_args__ = (Index("ix_generated_reports_user_created", "user_id", "created_at"),)
