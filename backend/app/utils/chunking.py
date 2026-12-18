"""Bounded page-aware text chunking utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page_number: int
    content: str
    token_count: int


_WHITESPACE_RE = re.compile(r"\s+")


def clean_extracted_text(text: str) -> str:
    """Normalize whitespace and strip control characters."""
    if not text:
        return ""
    cleaned = text.replace("\x00", " ")
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def chunk_pages(
    pages: list[tuple[int, str]],
    chunk_size_chars: int = 1100,
    overlap_chars: int = 160,
    max_chunks: int = 600,
) -> list[TextChunk]:
    """Split (page_number, text) pairs into bounded overlapping chunks."""
    chunks: list[TextChunk] = []
    idx = 0

    for page_number, raw_text in pages:
        text = clean_extracted_text(raw_text)
        if not text:
            continue

        start = 0
        length = len(text)
        while start < length:
            if len(chunks) >= max_chunks:
                return chunks

            end = min(start + chunk_size_chars, length)
            # Prefer breaking on a sentence or word boundary when possible
            if end < length:
                boundary = max(
                    text.rfind(". ", start + chunk_size_chars // 2, end),
                    text.rfind(" ", start + chunk_size_chars // 2, end),
                )
                if boundary > start:
                    end = boundary + 1

            segment = text[start:end].strip()
            if len(segment) >= 20:
                approx_tokens = max(1, len(segment.split()))
                chunks.append(
                    TextChunk(
                        chunk_index=idx,
                        page_number=page_number,
                        content=segment,
                        token_count=approx_tokens,
                    )
                )
                idx += 1

            if end >= length:
                break
            start = max(end - overlap_chars, start + 1)

    return chunks
