"""Markdown export for stored chat messages and their source citations."""

from __future__ import annotations

import re
from html import escape

from app.schemas.chat import CitationItem, MessageResponse


def _inline_text(value: object) -> str:
    """Keep titles and excerpts on one line and render them as literal text."""
    if not isinstance(value, str):
        return ""
    text = escape(" ".join(value.split()), quote=False)
    return re.sub(r"([\\`*_[\]~])", r"\\\1", text)


def _source_line(index: int, citation: CitationItem) -> str | None:
    fields = []
    title = _inline_text(citation.paper_title)
    if title:
        fields.append(title)
    if citation.page_number is not None:
        fields.append(f"Page {citation.page_number}")
    excerpt = _inline_text(citation.excerpt)
    if excerpt:
        fields.append(excerpt)
    if not fields:
        return None
    if citation.score is not None:
        fields.append(f"Score {citation.score}")
    return f"- [Source {index}] " + " — ".join(fields)


def conversation_markdown(title: str, messages: list[MessageResponse]) -> str:
    """Use the stored message order and number sources separately for each answer."""
    sections = [f"# {_inline_text(title) or 'Conversation'}"]
    for message in messages:
        speaker = "Assistant" if message.role == "assistant" else "User"
        sections.extend([f"## {speaker}", message.content])
        if message.role != "assistant":
            continue
        sources = []
        for index, citation in enumerate(message.citations, 1):
            line = _source_line(index, citation)
            if line:
                sources.append(line)
        if sources:
            sections.extend(["### Sources", "\n".join(sources)])
    return "\n\n".join(sections) + "\n"
