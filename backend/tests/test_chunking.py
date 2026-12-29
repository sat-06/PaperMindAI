"""Offline edge-case unit tests for backend.app.utils.chunking (#24)."""

from __future__ import annotations

from app.utils.chunking import chunk_pages, clean_extracted_text, select_representative_chunks


def test_empty_and_whitespace_control_pages_produce_no_chunks() -> None:
    assert clean_extracted_text("") == ""
    assert clean_extracted_text(" \t\x00\r\n  \f\v ") == ""
    assert chunk_pages([]) == []
    assert chunk_pages([(1, ""), (2, "   \t\x00\r\n  "), (3, "\f\v  ")]) == []


def test_short_fragments_below_min_length_are_skipped() -> None:
    assert chunk_pages([(1, "Too short.")]) == []
    assert chunk_pages([(1, "1234567890123456789")]) == []
    chunks = chunk_pages([(1, "12345678901234567890")])
    assert len(chunks) == 1
    assert chunks[0].content == "12345678901234567890"


def test_prefers_paragraph_and_sentence_boundaries() -> None:
    p1 = "First paragraph sentence one. " * 3
    p2 = "SecondParagraphDetailsHere. " * 3
    text = f"{p1.strip()}\n\n{p2.strip()}"
    chunks = chunk_pages([(1, text)], chunk_size_chars=105, overlap_chars=10)
    assert len(chunks) >= 2
    assert chunks[0].content.endswith("one.")


def test_overlap_and_stable_indices_across_pages() -> None:
    page1 = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron."
    page2 = "Rho sigma tau upsilon phi chi psi omega alpha beta gamma delta epsilon zeta eta."
    chunks = chunk_pages(
        [(1, page1), (2, page2)],
        chunk_size_chars=55,
        overlap_chars=15,
    )
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert chunks[0].page_number == 1
    assert any(c.page_number == 2 for c in chunks)
    p1_chunks = [c for c in chunks if c.page_number == 1]
    assert len(p1_chunks) >= 2
    tail = p1_chunks[0].content[-10:]
    assert any(w in p1_chunks[1].content for w in tail.split() if len(w) > 2)


def test_very_long_text_respects_max_chunks_bound() -> None:
    long_text = " ".join(f"word{i}" for i in range(5000))
    chunks = chunk_pages([(1, long_text)], chunk_size_chars=200, overlap_chars=30, max_chunks=7)
    assert len(chunks) == 7
    assert [c.chunk_index for c in chunks] == list(range(7))
    assert select_representative_chunks(chunks, max_chars=500)
