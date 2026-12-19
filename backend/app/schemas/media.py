"""Schemas for OCR, translation, audio summaries, reports, dashboard, and health."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class OcrProcessRequest(BaseModel):
    paper_id: str
    language: str = Field(default="en-IN", max_length=20)
    content_type: Literal["printed", "handwritten", "mixed"] = "printed"


class TranslationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=15000)
    source_language_code: str = Field(default="en-IN", max_length=20)
    target_language_code: str = Field(default="hi-IN", max_length=20)
    mode: Literal["formal", "modern-colloquial", "classic-colloquial", "code-mixed"] = "formal"


class TranslationResponse(BaseModel):
    source_language_code: str
    target_language_code: str
    translated_text: str
    chunks_processed: int


class LanguageOption(BaseModel):
    code: str
    name: str
    default_speaker: str | None = None


class AudioGenerateRequest(BaseModel):
    summary_id: str
    language_code: str = Field(default="en-IN", max_length=20)
    speaker: str | None = Field(default=None, max_length=80)
    pace: float = Field(default=1.0, ge=0.5, le=1.5)


class AudioFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    summary_id: str | None = None
    paper_id: str | None = None
    title: str
    language_code: str
    speaker: str
    mime_type: str
    file_size_bytes: int
    status: str
    error_message: str | None = None
    created_at: datetime


class ReportGenerateRequest(BaseModel):
    report_type: Literal["summary", "comparison", "research_gaps"]
    source_id: str
    file_format: Literal["pdf", "docx"] = "pdf"
    title: str | None = Field(default=None, max_length=300)


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    report_type: str
    file_format: str
    source_id: str
    file_size_bytes: int
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    total_papers: int
    processed_papers: int
    pending_papers: int
    failed_papers: int
    total_chunks: int
    total_conversations: int
    total_summaries: int
    total_comparisons: int
    total_gap_analyses: int
    total_reports: int
    total_audio_files: int
    recent_uploads: list[dict[str, Any]]
    recent_jobs: list[dict[str, Any]]
    papers_by_status: list[dict[str, Any]]
    papers_by_language: list[dict[str, Any]]


class LivenessResponse(BaseModel):
    status: str
    app_name: str
    version: str
    timestamp: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    database_connected: bool
    embedding_provider: str
    storage_provider: str
    timestamp: str
