"""ResearchGapAnalysis ORM model."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class ResearchGapAnalysis(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "research_gap_analyses"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    paper_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    common_themes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    existing_limitations: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    conflicting_findings: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    unexplored_directions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    research_opportunities: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    # Explicit separation between source-grounded claims and AI suggestions
    source_supported_claims: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    ai_suggestions: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    overview: Mapped[str] = mapped_column(Text, default="", nullable=False)

    user = relationship("User", back_populates="research_gaps")

    __table_args__ = (Index("ix_research_gaps_user_created", "user_id", "created_at"),)
