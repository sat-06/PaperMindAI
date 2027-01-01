"""Grounded RAG service with strict non-fabricated citations and page references."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Conversation, Message
from app.models.paper import PaperChunk, ResearchPaper
from app.models.user import User
from app.services.embedding_service import embedding_service
from app.services.sarvam_client import sarvam_client
from app.services.vector_service import vector_service


class RagService:
    """Manages research conversations and grounded Q&A with verified source citations."""

    async def _filter_owned_paper_ids(
        self, db: AsyncSession, user_id: str, paper_ids: list[str]
    ) -> list[str]:
        if not paper_ids:
            return []
        valid_rows = (
            await db.execute(
                select(ResearchPaper.id).where(
                    ResearchPaper.user_id == user_id,
                    ResearchPaper.id.in_(paper_ids),
                )
            )
        ).scalars().all()
        valid_set = set(valid_rows)
        if not valid_set:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="None of the selected papers are available. Please update your selection.",
            )
        return [pid for pid in dict.fromkeys(paper_ids) if pid in valid_set]

    async def create_conversation(
        self,
        db: AsyncSession,
        user: User,
        title: str,
        paper_ids: list[str],
    ) -> Conversation:
        paper_ids = await self._filter_owned_paper_ids(db, user.id, paper_ids)

        conv = Conversation(user_id=user.id, title=title.strip(), paper_ids=paper_ids)
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        return conv

    async def get_conversation(
        self, db: AsyncSession, user_id: str, conversation_id: str
    ) -> Conversation:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
        conv = result.scalar_one_or_none()
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        return conv

    async def list_conversations(self, db: AsyncSession, user_id: str) -> list[Conversation]:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_messages(
        self, db: AsyncSession, user_id: str, conversation_id: str
    ) -> list[Message]:
        await self.get_conversation(db, user_id, conversation_id)
        result = await db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.user_id == user_id,
            )
            .order_by(Message.created_at.asc())
        )
        return list(result.scalars().all())

    async def delete_conversation(
        self, db: AsyncSession, user_id: str, conversation_id: str
    ) -> None:
        conv = await self.get_conversation(db, user_id, conversation_id)
        await db.delete(conv)
        await db.commit()

    async def ask_question(
        self,
        db: AsyncSession,
        user: User,
        conversation_id: str,
        question: str,
        paper_ids: list[str] | None = None,
        top_k: int = 6,
    ) -> tuple[Message, Message]:
        conv = await self.get_conversation(db, user.id, conversation_id)
        # Omitted IDs reuse the conversation scope. An explicit [] searches all owned papers.
        if paper_ids is not None:
            owned_paper_ids = await self._filter_owned_paper_ids(db, user.id, paper_ids)
            target_paper_ids = owned_paper_ids or None
            if owned_paper_ids != conv.paper_ids:
                conv.paper_ids = owned_paper_ids
        else:
            target_paper_ids = conv.paper_ids or None

        # Persist user message first
        user_msg = Message(
            conversation_id=conv.id,
            user_id=user.id,
            role="user",
            content=question.strip(),
            citations=[],
            follow_up_questions=[],
        )
        db.add(user_msg)
        await db.flush()

        # Embed question and retrieve user-isolated chunks
        query_vec = await embedding_service.embed_query(question.strip())
        hits = await vector_service.search_user_chunks(
            db=db,
            user_id=user.id,
            query_vector=query_vec,
            top_k=top_k,
            paper_ids=target_paper_ids,
            min_score=0.05,
            query_text=question.strip(),
        )

        chunk_ids = [cid for cid, _ in hits]
        score_map = dict(hits)
        rows = []
        if chunk_ids:
            rows = (
                await db.execute(
                    select(PaperChunk, ResearchPaper.title)
                    .join(ResearchPaper, ResearchPaper.id == PaperChunk.paper_id)
                    .where(PaperChunk.id.in_(chunk_ids), PaperChunk.user_id == user.id)
                )
            ).all()

        chunk_lookup = {chunk.id: (chunk, title) for chunk, title in rows}
        ordered_contexts = []
        valid_citations = []

        for cid in chunk_ids:
            if cid not in chunk_lookup:
                continue
            chunk, paper_title = chunk_lookup[cid]
            # Cache hits may disappear before the database lookup. Number only
            # verified excerpts so the model's source index matches the citation.
            idx = len(valid_citations) + 1
            ordered_contexts.append(
                f"[Source {idx}] Paper: {paper_title} | Page: {chunk.page_number} | ChunkID: {chunk.id}\n"
                f"{chunk.content}"
            )
            valid_citations.append(
                {
                    "paper_id": chunk.paper_id,
                    "paper_title": paper_title,
                    "page_number": chunk.page_number,
                    "chunk_id": chunk.id,
                    "excerpt": chunk.content[:320],
                    "score": score_map.get(cid, 0.0),
                }
            )

        if not valid_citations:
            assistant_msg = Message(
                conversation_id=conv.id,
                user_id=user.id,
                role="assistant",
                content=(
                    "I could not find any indexed passages matching your question in the selected "
                    "papers. Please upload and process a research paper first, or broaden your "
                    "paper selection."
                ),
                citations=[],
                follow_up_questions=[],
            )
            db.add(assistant_msg)
            await db.commit()
            await db.refresh(user_msg)
            await db.refresh(assistant_msg)
            return user_msg, assistant_msg

        # Include last 4 conversation turns for continuity
        prior_messages = (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conv.id, Message.id != user_msg.id)
                .order_by(Message.created_at.desc())
                .limit(4)
            )
        ).scalars().all()
        history_text = "\n".join(
            f"{m.role.upper()}: {m.content[:500]}" for m in reversed(prior_messages)
        )

        system_prompt = (
            "You are PaperMindAI, a rigorous academic research assistant. "
            "Answer ONLY using the provided verified paper excerpts. "
            "Cite claims inline using [Source N] matching the exact source numbers provided. "
            "Never invent citations, page numbers, authors, or facts not present in the sources. "
            "Return JSON with keys: "
            '"answer" (string, clear markdown answer with [Source N] citations), '
            '"cited_source_indices" (list of integers for sources actually used), '
            '"follow_up_questions" (list of 2-3 concise academic follow-up questions).'
        )

        user_prompt = (
            f"Conversation history:\n{history_text or 'None'}\n\n"
            f"Research Question: {question.strip()}\n\n"
            f"Verified Paper Excerpts:\n\n" + "\n\n---\n\n".join(ordered_contexts)
        )

        result = await sarvam_client.chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.15,
            max_tokens=1800,
        )

        answer_text = str(result.get("answer") or "").strip()
        if not answer_text:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Sarvam AI returned an empty answer.",
            )

        # Filter citations strictly to indices grounded in our retrieved list
        cited_indices = result.get("cited_source_indices")
        if isinstance(cited_indices, list):
            seen_indices: set[int] = set()
            selected_citations = []
            for i in cited_indices:
                if isinstance(i, int) and 1 <= i <= len(valid_citations) and i not in seen_indices:
                    seen_indices.add(i)
                    selected_citations.append(valid_citations[i - 1])
        else:
            selected_citations = valid_citations

        follow_ups = [
            str(q).strip()
            for q in (result.get("follow_up_questions") or [])
            if str(q).strip()
        ][:3]

        if conv.title == "New Research Session":
            conv.title = question.strip()[:80]
        conv.updated_at = datetime.now(UTC)

        assistant_msg = Message(
            conversation_id=conv.id,
            user_id=user.id,
            role="assistant",
            content=answer_text,
            citations=selected_citations,
            follow_up_questions=follow_ups,
        )
        db.add(assistant_msg)
        await db.commit()
        await db.refresh(user_msg)
        await db.refresh(assistant_msg)
        return user_msg, assistant_msg


rag_service = RagService()
