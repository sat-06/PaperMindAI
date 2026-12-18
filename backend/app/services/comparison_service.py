"""Multi-paper structured comparison service."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comparison import Comparison
from app.models.paper import PaperChunk, ResearchPaper
from app.models.user import User
from app.services.sarvam_client import sarvam_client
from app.services.summary_service import _select_representative_chunks


class ComparisonService:
    async def generate_comparison(
        self,
        db: AsyncSession,
        user: User,
        paper_ids: list[str],
        title: str | None = None,
    ) -> Comparison:
        unique_ids = list(dict.fromkeys(paper_ids))
        if len(unique_ids) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Select at least 2 processed papers to compare.",
            )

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
        if len(papers) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least 2 completed papers owned by your account are required.",
            )

        paper_blocks: list[str] = []
        per_paper_budget = max(2500, 15000 // len(papers))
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
            paper_blocks.append(
                f"=== PAPER ID: {p.id} | TITLE: {p.title} ===\n{excerpt}"
            )

        system_prompt = (
            "You are a senior academic reviewer conducting a structured comparative analysis. "
            "Compare ONLY what is stated in the provided paper excerpts. If a detail (e.g. dataset) "
            "is not mentioned in a paper's excerpts, write 'Not specified in extracted excerpts'. "
            "Return JSON with keys:\n"
            '"title": short descriptive comparison title,\n'
            '"synthesis": 2-3 paragraph cross-paper synthesis,\n'
            '"comparison_matrix": list of objects (one per paper) with exact keys: '
            '"paper_id", "paper_title", "objectives", "methodologies", "datasets", "models", '
            '"results", "limitations", "contributions".'
        )

        data = await sarvam_client.chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "\n\n".join(paper_blocks)},
            ],
            temperature=0.15,
            max_tokens=2600,
        )

        paper_map = {p.id: p.title for p in papers}
        raw_matrix = data.get("comparison_matrix") or []
        clean_matrix: list[dict] = []
        for idx, row in enumerate(raw_matrix):
            if not isinstance(row, dict):
                continue
            pid = str(row.get("paper_id") or (papers[idx].id if idx < len(papers) else ""))
            ptitle = paper_map.get(pid, str(row.get("paper_title") or "Paper"))
            clean_matrix.append(
                {
                    "paper_id": pid,
                    "paper_title": ptitle,
                    "objectives": str(row.get("objectives") or "Not specified"),
                    "methodologies": str(row.get("methodologies") or "Not specified"),
                    "datasets": str(row.get("datasets") or "Not specified"),
                    "models": str(row.get("models") or "Not specified"),
                    "results": str(row.get("results") or "Not specified"),
                    "limitations": str(row.get("limitations") or "Not specified"),
                    "contributions": str(row.get("contributions") or "Not specified"),
                }
            )

        comp = Comparison(
            user_id=user.id,
            title=(title or str(data.get("title") or "Multi-Paper Comparison")).strip()[:300],
            paper_ids=[p.id for p in papers],
            comparison_matrix=clean_matrix,
            synthesis=str(data.get("synthesis") or "").strip() or "Comparison completed.",
        )
        db.add(comp)
        await db.commit()
        await db.refresh(comp)
        return comp

    async def list_comparisons(self, db: AsyncSession, user_id: str) -> list[Comparison]:
        rows = (
            await db.execute(
                select(Comparison)
                .where(Comparison.user_id == user_id)
                .order_by(Comparison.created_at.desc())
            )
        ).scalars().all()
        return list(rows)

    async def get_comparison(
        self, db: AsyncSession, user_id: str, comparison_id: str
    ) -> Comparison:
        row = (
            await db.execute(
                select(Comparison).where(
                    Comparison.id == comparison_id, Comparison.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Comparison not found.")
        return row

    async def delete_comparison(
        self, db: AsyncSession, user_id: str, comparison_id: str
    ) -> None:
        comp = await self.get_comparison(db, user_id, comparison_id)
        await db.delete(comp)
        await db.commit()


comparison_service = ComparisonService()
