"""RAG Research Assistant conversation and messaging routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.chat import (
    ConversationDetailResponse,
    ConversationResponse,
    CreateConversationRequest,
    MessageResponse,
    SendMessageRequest,
)
from app.services.rag_service import rag_service
from app.utils.chat_export import conversation_markdown

router = APIRouter(prefix="/api/chat", tags=["AI Research Assistant"])


@router.get("/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    convs = await rag_service.list_conversations(db, current_user.id)
    return [ConversationResponse.model_validate(c) for c in convs]


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await rag_service.create_conversation(
        db=db,
        user=current_user,
        title=payload.title,
        paper_ids=payload.paper_ids,
    )
    return ConversationResponse.model_validate(conv)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _conversation_detail(db, current_user.id, conversation_id)


async def _conversation_detail(
    db: AsyncSession, user_id: str, conversation_id: str
) -> ConversationDetailResponse:
    conv = await rag_service.get_conversation(db, user_id, conversation_id)
    msgs = await rag_service.get_messages(db, user_id, conversation_id)
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        paper_ids=conv.paper_ids,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[MessageResponse.model_validate(message) for message in msgs],
    )


@router.get("/conversations/{conversation_id}/export", response_class=Response)
async def export_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _conversation_detail(db, current_user.id, conversation_id)
    return Response(
        content=conversation_markdown(conversation.title, conversation.messages),
        media_type="text/markdown",
        headers={
            "Content-Disposition": 'attachment; filename="conversation.md"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
    dependencies=[Depends(enforce_rate_limit)],
)
async def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_msg, assistant_msg = await rag_service.ask_question(
        db=db,
        user=current_user,
        conversation_id=conversation_id,
        question=payload.question,
        paper_ids=payload.paper_ids,
        top_k=payload.top_k,
    )

    return [
        MessageResponse.model_validate(user_msg),
        MessageResponse.model_validate(assistant_msg),
    ]


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await rag_service.delete_conversation(
        db, current_user.id, conversation_id
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
