"""Dashboard aggregation statistics routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.audio_file import AudioFile
from app.models.chat import Conversation
from app.models.comparison import Comparison
from app.models.paper import PaperChunk, ResearchPaper
from app.models.processing_job import ProcessingJob
from app.models.report import GeneratedReport
from app.models.research_gap import ResearchGapAnalysis
from app.models.summary import Summary
from app.models.user import User
from app.schemas.media import DashboardStatsResponse

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = current_user.id

    status_rows = (
        await db.execute(
            select(ResearchPaper.status, func.count(ResearchPaper.id))
            .where(ResearchPaper.user_id == uid)
            .group_by(ResearchPaper.status)
        )
    ).all()
    status_counts = {s: c for s, c in status_rows}

    lang_rows = (
        await db.execute(
            select(ResearchPaper.language, func.count(ResearchPaper.id))
            .where(ResearchPaper.user_id == uid)
            .group_by(ResearchPaper.language)
        )
    ).all()

    total_papers = sum(status_counts.values())
    processed_papers = status_counts.get("completed", 0)
    pending_papers = (
        status_counts.get("pending", 0)
        + status_counts.get("processing", 0)
        + status_counts.get("queued", 0)
    )
    failed_papers = status_counts.get("failed", 0)

    total_chunks = (
        await db.execute(select(func.count(PaperChunk.id)).where(PaperChunk.user_id == uid))
    ).scalar_one()
    total_conversations = (
        await db.execute(select(func.count(Conversation.id)).where(Conversation.user_id == uid))
    ).scalar_one()
    total_summaries = (
        await db.execute(select(func.count(Summary.id)).where(Summary.user_id == uid))
    ).scalar_one()
    total_comparisons = (
        await db.execute(select(func.count(Comparison.id)).where(Comparison.user_id == uid))
    ).scalar_one()
    total_gap_analyses = (
        await db.execute(
            select(func.count(ResearchGapAnalysis.id)).where(ResearchGapAnalysis.user_id == uid)
        )
    ).scalar_one()
    total_reports = (
        await db.execute(
            select(func.count(GeneratedReport.id)).where(GeneratedReport.user_id == uid)
        )
    ).scalar_one()
    total_audio_files = (
        await db.execute(select(func.count(AudioFile.id)).where(AudioFile.user_id == uid))
    ).scalar_one()

    recent_papers = (
        await db.execute(
            select(ResearchPaper)
            .where(ResearchPaper.user_id == uid)
            .order_by(ResearchPaper.created_at.desc())
            .limit(5)
        )
    ).scalars().all()

    recent_jobs = (
        await db.execute(
            select(ProcessingJob, ResearchPaper.title)
            .join(ResearchPaper, ResearchPaper.id == ProcessingJob.paper_id)
            .where(ProcessingJob.user_id == uid)
            .order_by(ProcessingJob.created_at.desc())
            .limit(6)
        )
    ).all()

    return DashboardStatsResponse(
        total_papers=total_papers,
        processed_papers=processed_papers,
        pending_papers=pending_papers,
        failed_papers=failed_papers,
        total_chunks=total_chunks,
        total_conversations=total_conversations,
        total_summaries=total_summaries,
        total_comparisons=total_comparisons,
        total_gap_analyses=total_gap_analyses,
        total_reports=total_reports,
        total_audio_files=total_audio_files,
        recent_uploads=[
            {
                "id": p.id,
                "title": p.title,
                "status": p.status,
                "page_count": p.page_count,
                "chunk_count": p.chunk_count,
                "created_at": p.created_at.isoformat(),
            }
            for p in recent_papers
        ],
        recent_jobs=[
            {
                "id": j.id,
                "paper_id": j.paper_id,
                "paper_title": title,
                "job_type": j.job_type,
                "status": j.status,
                "progress_pct": j.progress_pct,
                "created_at": j.created_at.isoformat(),
            }
            for j, title in recent_jobs
        ],
        papers_by_status=[{"name": s.title(), "value": c} for s, c in status_rows],
        papers_by_language=[{"language": lang, "count": cnt} for lang, cnt in lang_rows],
    )
