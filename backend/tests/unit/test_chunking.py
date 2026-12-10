from __future__ import annotations

import pytest

from app.ingestion.chunking import chunk_pages
from app.ingestion.pdf import ExtractedPage


def make_pages() -> list[ExtractedPage]:
    return [
        ExtractedPage(
            page_number=1,
            section_heading="Introduction",
            text=(
                "Retrieval augmented generation combines a retriever with a language model. "
                "The retriever selects passages from a private corpus.\n\n"
                "A grounded answer should cite the document and page that support each claim. "
                "If no relevant passage is found the assistant should say so."
            ),
        ),
        ExtractedPage(
            page_number=2,
            section_heading="Methods",
            text=(
                "We split documents into overlapping chunks and embed each chunk with a "
                "sentence embedding model. Chunk overlap preserves ideas across boundaries.\n\n"
                "Chunks inherit page numbers so citations can be traced back to the source."
            ),
        ),
        ExtractedPage(
            page_number=3,
            section_heading="Results",
            text=("Retrieval quality was measured with recall at k. Citation accuracy was "
                  "checked against the annotated pages."),
        ),
    ]


def test_chunks_respect_max_chars() -> None:
    chunks = chunk_pages(make_pages(), max_chars=300, overlap_chars=60)
    assert len(chunks) >= 3
    assert all(len(chunk.content) <= 300 for chunk in chunks)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_page_ranges_are_monotonic_and_accurate() -> None:
    pages = make_pages()
    chunks = chunk_pages(pages, max_chars=250, overlap_chars=50)
    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 3
    previous_start = 0
    for chunk in chunks:
        assert 1 <= chunk.page_start <= chunk.page_end <= 3
        assert chunk.page_start >= previous_start
        previous_start = chunk.page_start
    for chunk in chunks:
        if "sentence embedding model" in chunk.content:
            assert chunk.page_start <= 2 <= chunk.page_end


def test_chunks_never_cross_page_boundaries() -> None:
    pages = make_pages()
    chunks = chunk_pages(pages, max_chars=250, overlap_chars=50)
    assert all(chunk.page_start == chunk.page_end for chunk in chunks)
    assert {chunk.page_start for chunk in chunks} == {1, 2, 3}


def test_adjacent_chunks_overlap() -> None:
    paragraphs = [
        f"Paragraph {index} explains retrieval, citation, and evidence checks in detail."
        for index in range(12)
    ]
    page = ExtractedPage(1, "\n\n".join(paragraphs), "Long")
    chunks = chunk_pages([page], max_chars=300, overlap_chars=80)
    assert len(chunks) > 1
    overlapping_pairs = 0
    for first, second in zip(chunks, chunks[1:], strict=False):
        tail = first.content[-80:]
        if any(tail[i : i + 20] in second.content for i in range(0, len(tail) - 20)):
            overlapping_pairs += 1
    assert overlapping_pairs >= 1


def test_empty_pages_produce_no_chunks() -> None:
    assert chunk_pages([], max_chars=300, overlap_chars=50) == []
    assert chunk_pages([ExtractedPage(1, "", "Intro")], max_chars=300, overlap_chars=50) == []


def test_very_long_paragraph_is_split() -> None:
    paragraphs = [
        f"Sentence number {index} discusses retrieval and citations." for index in range(300)
    ]
    page = ExtractedPage(1, "\n\n".join(paragraphs), "Long")
    chunks = chunk_pages([page], max_chars=400, overlap_chars=80)
    assert len(chunks) > 5
    assert all(len(chunk.content) <= 400 for chunk in chunks)


def test_invalid_parameters_raise() -> None:
    with pytest.raises(ValueError):
        chunk_pages([], max_chars=100, overlap_chars=100)
    with pytest.raises(ValueError):
        chunk_pages([], max_chars=50, overlap_chars=10)
