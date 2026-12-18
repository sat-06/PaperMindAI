"""Structured research paper summarization service."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper import PaperChunk, ResearchPaper
from app.models.summary import Summary
from app.models.user import User
from app.services.paper_service import paper_service
from app.services.sarvam_client import sarvam_client


def _select_representative_chunks(chunks: list[PaperChunk], max_chars: int = 16000) -> str:
    """Select evenly spaced chunks across the paper within a bounded prompt budget."""
    if not chunks:
        return ""
    if len(chunks) <= 14:
        selected = chunks
    else:
        step = max(1, len(chunks) // 14)
        selected = chunks[::step][:14]
        if chunks[-1] not in selected:
            selected[-1] = chunks[-1]

    parts: list[str] = []
    total = 0
    for c in selected:
        block = f"[Page {c.page_number}] {c.content}"
        if total + len(block) > max_chars:
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)


class SummaryService:
    async def generate_summary(
        self,
        db: AsyncSession,
        user: User,
        paper_id: str,
        detail_level: str = "detailed",
    ) -> Summary:
        paper = await paper_service.get_user_paper(db, user.id, paper_id)
        if paper.status != "completed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Paper must be processed before generating a summary.",
            )

        chunks = list(
            (
                await db.execute(
                    select(PaperChunk)
                    .where(PaperChunk.paper_id == paper.id, PaperChunk.user_id == user.id)
                    .order_by(PaperChunk.chunk_index.asc())
                )
            )
            .scalars()
            .all()
        )
        context_text = _select_representative_chunks(chunks)

        system_prompt = (
            "You are an expert academic research analyst. Produce a grounded structured summary "
            "using ONLY the provided paper excerpts. Do not fabricate metrics or claims. "
            "Return JSON with exact keys: "
            '"concise_summary" (string, 3-4 sentences), '
            '"detailed_summary" (string, 3-4 rich paragraphs), '
            '"objectives" (list of strings), '
            '"methodology" (string), '
            '"findings" (list of strings), '
            '"limitations" (list of strings), '
            '"conclusions" (string).'
        )
        user_prompt = (
            f"Paper Title: {paper.title}\n"
            f"Authors: {paper.authors or 'Unknown'}\n"
            f"Detail Level: {detail_level}\n\n"
            f"Excerpts:\n{context_text}"
        )

        data = await sarvam_client.chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.15,
            max_tokens=2200,
        )

        summary = Summary(
            user_id=user.id,
            paper_id=paper.id,
            detail_level=detail_level,
            concise_summary=str(data.get("concise_summary") or "").strip() or "No summary generated.",
            detailed_summary=str(data.get("detailed_summary") or "").strip()
            or str(data.get("concise_summary") or "").strip(),
            objectives=[str(x).strip() for x in (data.get("objectives") or []) if str(x).strip()],
            methodology=str(data.get("methodology") or "").strip() or "Not explicitly stated.",
            findings=[str(x).strip() for x in (data.get("findings") or []) if str(x).strip()],
            limitations=[str(x).strip() for x in (data.get("limitations") or []) if str(x).strip()],
            conclusions=str(data.get("conclusions") or "").strip() or "Not explicitly stated.",
        )
        db.add(summary)
        await db.commit()
        await db.refresh(summary)
        return summary

    async def list_summaries(
        self, db: AsyncSession, user_id: str, paper_id: str | None = None
    ) -> list[tuple[Summary, str]]:
        stmt = (
            select(Summary, ResearchPaper.title)
            .join(ResearchPaper, ResearchPaper.id == Summary.paper_id)
            .where(Summary.user_id == user_id)
            .order_by(Summary.created_at.desc())
        )
        if paper_id:
            stmt = stmt.where(Summary.paper_id == paper_id)
        return list((await db.execute(stmt)).all())

    async def get_summary(
        self, db: AsyncSession, user_id: str, summary_id: str
    ) -> tuple[Summary, str]:
        row = (
            await db.execute(
                select(Summary, ResearchPaper.title)
                .join(ResearchPaper, ResearchPaper.id == Summary.paper_id)
                .where(Summary.id == summary_id, Summary.user_id == user_id)
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Summary not found.",
            )
        return row[0], row[1]

    async def delete_summary(self, db: AsyncSession, user_id: str, summary_id: str) -> None:
        summary, _ = await self.get_summary(db, user_id, summary_id)
        await db.delete(summary)
        await db.commit()


summary_service = SummaryService()
