"""Multi-paper Comparison ORM model."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Comparison(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "comparisons"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    paper_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # List of dicts: {paper_id, paper_title, objectives, methodologies, datasets, models, results, limitations, contributions}
    comparison_matrix: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    synthesis: Mapped[str] = mapped_column(Text, nullable=False)

    user = relationship("User", back_populates="comparisons")

    __table_args__ = (Index("ix_comparisons_user_created", "user_id", "created_at"),)
