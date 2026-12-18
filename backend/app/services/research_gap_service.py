"""Research gap analysis service distinguishing source claims from AI suggestions."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper import PaperChunk, ResearchPaper
from app.models.research_gap import ResearchGapAnalysis
from app.models.user import User
from app.services.sarvam_client import sarvam_client
from app.services.summary_service import _select_representative_chunks


class ResearchGapService:
    async def analyze_gaps(
        self,
        db: AsyncSession,
        user: User,
        paper_ids: list[str],
        title: str | None = None,
    ) -> ResearchGapAnalysis:
        unique_ids = list(dict.fromkeys(paper_ids))
        papers = list(
            (
                await db.execute(
                    select(ResearchPaper).where(
                        ResearchPaper.user_id == user.id,
                        ResearchPaper.id.in_(unique_ids),
                        ResearchPaper.status == "completed",
                    )
                )
            )
            .scalars()
            .all()
        )
        if not papers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Select at least 1 completed paper owned by your account.",
            )

        per_paper_budget = max(2500, 15000 // len(papers))
        paper_blocks: list[str] = []
        for p in papers:
            chunks = list(
                (
                    await db.execute(
                        select(PaperChunk)
                        .where(PaperChunk.paper_id == p.id, PaperChunk.user_id == user.id)
                        .order_by(PaperChunk.chunk_index.asc())
                    )
                )
                .scalars()
                .all()
            )
            excerpt = _select_representative_chunks(chunks, max_chars=per_paper_budget)
            paper_blocks.append(f"=== PAPER: {p.title} ===\n{excerpt}")

        system_prompt = (
            "You are a principal academic investigator identifying research gaps. "
            "Strictly distinguish between (A) claims directly supported by the provided paper text "
            "(with exact paper title and page number) and (B) AI-proposed future directions. "
            "Return JSON with exact keys:\n"
            '"title": string,\n'
            '"overview": string (2 concise paragraphs),\n'
            '"common_themes": list of strings,\n'
            '"existing_limitations": list of {"limitation": str, "paper_title": str, "page_reference": str},\n'
            '"conflicting_findings": list of {"topic": str, "summary": str, "papers_involved": list[str]},\n'
            '"unexplored_directions": list of strings,\n'
            '"research_opportunities": list of {"title": str, "rationale": str, "proposed_approach": str},\n'
            '"source_supported_claims": list of {"claim": str, "paper_title": str, "page_reference": str},\n'
            '"ai_suggestions": list of {"suggestion": str, "rationale": str, "confidence": str}.'
        )

        data = await sarvam_client.chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "\n\n".join(paper_blocks)},
            ],
            temperature=0.2,
            max_tokens=2600,
        )

        analysis = ResearchGapAnalysis(
            user_id=user.id,
            title=(title or str(data.get("title") or "Research Gap Analysis")).strip()[:300],
            paper_ids=[p.id for p in papers],
            overview=str(data.get("overview") or "").strip(),
            common_themes=[str(x) for x in (data.get("common_themes") or [])],
            existing_limitations=[
                x for x in (data.get("existing_limitations") or []) if isinstance(x, dict)
            ],
            conflicting_findings=[
                x for x in (data.get("conflicting_findings") or []) if isinstance(x, dict)
            ],
            unexplored_directions=[str(x) for x in (data.get("unexplored_directions") or [])],
            research_opportunities=[
                x for x in (data.get("research_opportunities") or []) if isinstance(x, dict)
            ],
            source_supported_claims=[
                x for x in (data.get("source_supported_claims") or []) if isinstance(x, dict)
            ],
            ai_suggestions=[
                x for x in (data.get("ai_suggestions") or []) if isinstance(x, dict)
            ],
        )
        db.add(analysis)
        await db.commit()
        await db.refresh(analysis)
        return analysis

    async def list_analyses(
        self, db: AsyncSession, user_id: str
    ) -> list[ResearchGapAnalysis]:
        rows = (
            await db.execute(
                select(ResearchGapAnalysis)
                .where(ResearchGapAnalysis.user_id == user_id)
                .order_by(ResearchGapAnalysis.created_at.desc())
            )
        ).scalars().all()
        return list(rows)

    async def get_analysis(
        self, db: AsyncSession, user_id: str, analysis_id: str
    ) -> ResearchGapAnalysis:
        row = (
            await db.execute(
                select(ResearchGapAnalysis).where(
                    ResearchGapAnalysis.id == analysis_id,
                    ResearchGapAnalysis.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Research gap analysis not found.")
        return row

    async def delete_analysis(
        self, db: AsyncSession, user_id: str, analysis_id: str
    ) -> None:
        row = await self.get_analysis(db, user_id, analysis_id)
        await db.delete(row)
        await db.commit()


research_gap_service = ResearchGapService()
