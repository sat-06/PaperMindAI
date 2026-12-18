"""Summary, Comparison, and ResearchGapAnalysis ORM models."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Summary(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "summaries"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    paper_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_papers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    detail_level: Mapped[str] = mapped_column(String(20), default="detailed", nullable=False)
    concise_summary: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_summary: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    methodology: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    conclusions: Mapped[str] = mapped_column(Text, nullable=False)

    user = relationship("User", back_populates="summaries")
    paper = relationship("ResearchPaper", back_populates="summaries")
    audio_files = relationship("AudioFile", back_populates="summary")

    __table_args__ = (Index("ix_summaries_user_paper", "user_id", "paper_id"),)
