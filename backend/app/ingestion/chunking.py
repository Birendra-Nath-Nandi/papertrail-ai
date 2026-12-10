from __future__ import annotations

import re
from dataclasses import dataclass

from app.ingestion.pdf import ExtractedPage


@dataclass(frozen=True, slots=True)
class ParagraphUnit:
    text: str
    page_number: int
    section_heading: str | None = None
    is_overlap: bool = False


@dataclass(frozen=True, slots=True)
class TextChunk:
    chunk_index: int
    page_start: int
    page_end: int
    section_heading: str | None
    content: str


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
SEPARATOR = "\n\n"


def _hard_wrap(text: str, max_chars: int) -> list[str]:
    parts: list[str] = []
    remaining = text
    while len(remaining) > max_chars:
        window = remaining[:max_chars]
        split_at = window.rfind(" ")
        if split_at < max_chars // 2:
            split_at = max_chars
        parts.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        parts.append(remaining)
    return [part for part in parts if part]


def _split_long_paragraph(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_SPLIT.split(text):
        if len(sentence) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(_hard_wrap(sentence, max_chars))
            continue
        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                pieces.append(current)
            current = sentence
    if current:
        pieces.append(current)
    return [piece for piece in pieces if piece]


def build_units(pages: list[ExtractedPage], *, max_chars: int) -> list[ParagraphUnit]:
    units: list[ParagraphUnit] = []
    for page in pages:
        for paragraph in page.text.split(SEPARATOR):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            for piece in _split_long_paragraph(paragraph, max_chars):
                units.append(
                    ParagraphUnit(
                        text=piece,
                        page_number=page.page_number,
                        section_heading=page.section_heading,
                    )
                )
    return units


def _buffer_length(buffer: list[ParagraphUnit]) -> int:
    if not buffer:
        return 0
    return sum(len(unit.text) for unit in buffer) + len(SEPARATOR) * (len(buffer) - 1)


def _overlap_tail(buffer: list[ParagraphUnit], overlap_chars: int) -> ParagraphUnit | None:
    if not buffer or overlap_chars <= 0:
        return None
    last = buffer[-1]
    text = last.text
    if len(text) <= overlap_chars:
        tail = text
    else:
        tail = text[-overlap_chars:]
        space_index = tail.find(" ")
        if space_index != -1:
            tail = tail[space_index + 1 :]
    tail = tail.strip()
    if not tail:
        return None
    return ParagraphUnit(
        text=tail,
        page_number=last.page_number,
        section_heading=last.section_heading,
        is_overlap=True,
    )


def chunk_pages(
    pages: list[ExtractedPage],
    *,
    max_chars: int = 1600,
    overlap_chars: int = 200,
) -> list[TextChunk]:
    """Split page-aware text into overlapping chunks with accurate page ranges."""
    if max_chars < 100:
        raise ValueError("max_chars must be at least 100")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be >= 0 and smaller than max_chars")

    units = build_units(pages, max_chars=max_chars)
    chunks: list[TextChunk] = []
    buffer: list[ParagraphUnit] = []
    current_page: int | None = None

    def emit() -> None:
        content = SEPARATOR.join(unit.text for unit in buffer).strip()
        if not content or all(unit.is_overlap for unit in buffer):
            return
        pages_present = [unit.page_number for unit in buffer]
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                page_start=min(pages_present),
                page_end=max(pages_present),
                section_heading=buffer[0].section_heading,
                content=content,
            )
        )

    for unit in units:
        # Keep every chunk on one page so its citation points at exactly the
        # page a reader should verify. Long pages are split further below.
        if current_page is not None and unit.page_number != current_page:
            emit()
            buffer = []
        current_page = unit.page_number

        candidate = _buffer_length(buffer) + (len(SEPARATOR) if buffer else 0) + len(unit.text)
        if buffer and candidate > max_chars:
            emit()
            overlap = _overlap_tail(buffer, overlap_chars)
            buffer = [overlap] if overlap else []
            if buffer and _buffer_length(buffer) + len(SEPARATOR) + len(unit.text) > max_chars:
                buffer = []
        buffer.append(unit)

    if buffer:
        emit()

    return chunks
