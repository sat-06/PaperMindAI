"""RAG conversation and citation schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CitationItem(BaseModel):
    paper_id: str
    paper_title: str
    page_number: int
    chunk_id: str
    excerpt: str
    score: float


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


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    paper_ids: list[str]
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = Field(default_factory=list)
