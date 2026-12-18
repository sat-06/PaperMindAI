"""Schemas for summarization, paper comparison, research gaps, and semantic search."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GenerateSummaryRequest(BaseModel):
    paper_id: str
    detail_level: Literal["concise", "detailed"] = "detailed"


class SummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    paper_id: str
    paper_title: str | None = None
    detail_level: str
    concise_summary: str
    detailed_summary: str
    objectives: list[str]
    methodology: str
    findings: list[str]
    limitations: list[str]
    conclusions: str
    created_at: datetime


class GenerateComparisonRequest(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    paper_ids: list[str] = Field(min_length=2, max_length=6)


class ComparisonMatrixRow(BaseModel):
    paper_id: str
    paper_title: str
    objectives: str
    methodologies: str
    datasets: str
    models: str
    results: str
    limitations: str
    contributions: str


class ComparisonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    paper_ids: list[str]
    comparison_matrix: list[ComparisonMatrixRow]
    synthesis: str
    created_at: datetime


class GenerateResearchGapRequest(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    paper_ids: list[str] = Field(min_length=1, max_length=8)


class GapClaimItem(BaseModel):
    claim: str
    paper_title: str
    page_reference: str
    evidence_type: Literal["source_supported", "ai_suggestion"] = "source_supported"


class ResearchGapResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    paper_ids: list[str]
    overview: str
    common_themes: list[str]
    existing_limitations: list[dict]
    conflicting_findings: list[dict]
    unexplored_directions: list[str]
    research_opportunities: list[dict]
    source_supported_claims: list[dict]
    ai_suggestions: list[dict]
    created_at: datetime


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    paper_ids: list[str] | None = None
    top_k: int = Field(default=10, ge=1, le=30)
    min_score: float = Field(default=0.1, ge=0.0, le=1.0)


class SearchHit(BaseModel):
    chunk_id: str
    paper_id: str
    paper_title: str
    page_number: int
    chunk_index: int
    content: str
    score: float
    tags: list[str] = Field(default_factory=list)


class SemanticSearchResponse(BaseModel):
    query: str
    total_hits: int
    hits: list[SearchHit]
