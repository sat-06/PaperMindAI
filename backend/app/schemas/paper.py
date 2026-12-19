"""Research paper and processing job schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PaperUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=400)
    authors: str | None = Field(default=None, max_length=500)
    publication_year: int | None = Field(default=None, ge=1900, le=2100)
    venue: str | None = Field(default=None, max_length=255)
    abstract: str | None = None
    tags: list[str] | None = None


class PaperChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    paper_id: str
    chunk_index: int
    page_number: int
    content: str
    token_count: int


class ProcessingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    paper_id: str
    job_type: str
    status: str
    progress_pct: int
    pages_processed: int
    total_pages: int
    external_job_id: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class PaperResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    authors: str | None = None
    publication_year: int | None = None
    venue: str | None = None
    abstract: str | None = None
    tags: list[str]
    language: str
    original_filename: str
    file_size_bytes: int
    page_count: int
    chunk_count: int
    extraction_method: str
    is_scanned: bool
    status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class PaperDetailResponse(PaperResponse):
    chunks_preview: list[PaperChunkResponse] = Field(default_factory=list)
    latest_job: ProcessingJobResponse | None = None
    download_url: str | None = None


class PaperStatusResponse(BaseModel):
    paper_id: str
    status: str
    error_message: str | None = None
    page_count: int
    chunk_count: int
    extraction_method: str
    is_scanned: bool
    latest_job: ProcessingJobResponse | None = None
