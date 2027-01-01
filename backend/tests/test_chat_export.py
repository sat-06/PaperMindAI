"""Conversation exports use only the owner's stored messages and citations."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.security import create_access_token
from app.models.chat import Conversation, Message
from app.models.user import User


def headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(subject=user.id)}"}


@pytest.mark.asyncio
async def test_export_preserves_message_order_and_saved_sources(client, db_session):
    owner = User(email="export-owner@example.test", full_name="Owner", password_hash="test")
    db_session.add(owner)
    await db_session.flush()
    conversation = Conversation(user=owner, title="Research notes – भाषा")
    start = datetime(2026, 1, 1, tzinfo=UTC)
    conversation.messages = [
        Message(
            user_id=owner.id,
            role="assistant",
            content="Second answer [Source 1]",
            citations=[{"paper_title": "Review", "page_number": 4}],
            created_at=start + timedelta(seconds=3),
        ),
        Message(
            user_id=owner.id,
            role="assistant",
            content="First answer [Source 1]\n\n**Evidence**",
            citations=[{
                "paper_id": "private-paper-id",
                "chunk_id": "private-chunk-id",
                "paper_title": "Study A",
                "page_number": 12,
                "excerpt": "Measured & verified",
                "score": 0.75,
            }],
            created_at=start + timedelta(seconds=1),
        ),
        Message(
            user_id=owner.id,
            role="user",
            content="First question",
            citations=[{"paper_title": "Ignore user citations"}],
            created_at=start,
        ),
        Message(
            user_id=owner.id,
            role="user",
            content="Next question",
            created_at=start + timedelta(seconds=2),
        ),
    ]
    db_session.add(conversation)
    await db_session.commit()

    response = await client.get(
        f"/api/chat/conversations/{conversation.id}/export", headers=headers(owner)
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.headers["content-disposition"] == 'attachment; filename="conversation.md"'
    assert "no-store" in response.headers["cache-control"]
    assert response.text == (
        "# Research notes – भाषा\n\n"
        "## User\n\nFirst question\n\n"
        "## Assistant\n\nFirst answer [Source 1]\n\n**Evidence**\n\n"
        "### Sources\n\n- [Source 1] Study A — Page 12 — Measured &amp; verified — Score 0.75\n\n"
        "## User\n\nNext question\n\n"
        "## Assistant\n\nSecond answer [Source 1]\n\n"
        "### Sources\n\n- [Source 1] Review — Page 4\n"
    )


@pytest.mark.asyncio
async def test_export_handles_missing_metadata_and_empty_conversations(client, db_session):
    owner = User(email="export-partial@example.test", full_name="Owner", password_hash="test")
    conversation = Conversation(user=owner, title="Notes")
    db_session.add(conversation)
    await db_session.commit()
    path = f"/api/chat/conversations/{conversation.id}/export"
    empty = await client.get(path, headers=headers(owner))
    assert empty.text == "# Notes\n"

    db_session.add_all([
        Message(
            conversation_id=conversation.id,
            user_id=owner.id,
            role="assistant",
            content="Partial sources",
            citations=[
                {"paper_title": "Title only", "page_number": None},
                {},
                {"page_number": "8"},
                {"excerpt": "Excerpt only", "score": None},
                None,
                {"paper_id": "private-id", "page_number": "invalid"},
            ],
        ),
        Message(
            conversation_id=conversation.id,
            user_id=owner.id,
            role="assistant",
            content="No sources",
            citations=[],
        ),
    ])
    await db_session.commit()
    detail = await client.get(path.removesuffix("/export"), headers=headers(owner))
    assert detail.status_code == 200
    citations = detail.json()["messages"][0]["citations"]
    assert citations[0]["page_number"] is None
    assert citations[2]["page_number"] == 8
    assert citations[4]["paper_title"] is None
    response = await client.get(path, headers=headers(owner))
    assert response.status_code == 200
    assert response.text == (
        "# Notes\n\n## Assistant\n\nPartial sources\n\n### Sources\n\n"
        "- [Source 1] Title only\n- [Source 3] Page 8\n- [Source 4] Excerpt only\n\n"
        "## Assistant\n\nNo sources\n"
    )


@pytest.mark.asyncio
async def test_export_requires_conversation_ownership(client, db_session):
    owner = User(email="export-private@example.test", full_name="Owner", password_hash="test")
    other = User(email="export-other@example.test", full_name="Other", password_hash="test")
    conversation = Conversation(user=owner, title="Private conversation")
    db_session.add_all([conversation, other])
    await db_session.commit()
    path = f"/api/chat/conversations/{conversation.id}/export"

    assert (await client.get(path)).status_code == 401
    response = await client.get(path, headers=headers(other))
    assert response.status_code == 404
    assert "Private conversation" not in response.text
