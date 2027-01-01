"""RAG conversation and citation schemas."""

from __future__ import annotations

from datetime import datetime
from math import isfinite

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CitationItem(BaseModel):
    paper_id: str | None = None
    paper_title: str | None = None
    page_number: int | None = None
    chunk_id: str | None = None
    excerpt: str | None = None
    score: float | None = None

    @field_validator("paper_title", "excerpt", "paper_id", "chunk_id", mode="before")
    @classmethod
    def valid_text(cls, value: object) -> str | None:
        return value if isinstance(value, str) and value.strip() else None

    @field_validator("page_number", mode="before")
    @classmethod
    def valid_page(cls, value: object) -> int | None:
        if isinstance(value, str) and value.isdecimal() and len(value) <= 10:
            value = int(value)
        return value if type(value) is int and value > 0 else None

    @field_validator("score", mode="before")
    @classmethod
    def valid_score(cls, value: object) -> float | None:
        return value if type(value) in (float, int) and isfinite(value) else None


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Research Session", min_length=1, max_length=250)
    paper_ids: list[str] = Field(default_factory=list)


class SendMessageRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    paper_ids: list[str] | None = None
    top_k: int = Field(default=6, ge=1, le=12)


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    citations: list[CitationItem]
    follow_up_questions: list[str]
    created_at: datetime

    @field_validator("citations", mode="before")
    @classmethod
    def stored_citations(cls, value: object) -> list:
        if not isinstance(value, list):
            return []
        # Keep the original positions so [Source N] still points to the right record.
        return [item if isinstance(item, (dict, CitationItem)) else {} for item in value]


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    paper_ids: list[str]
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = Field(default_factory=list)
