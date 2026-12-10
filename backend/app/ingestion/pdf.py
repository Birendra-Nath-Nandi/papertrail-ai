from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import pymupdf

logger = logging.getLogger(__name__)

MIN_EXTRACTABLE_CHARS = 40
MAX_HEADING_LENGTH = 500


class PdfProcessingError(Exception):
    """Base error for PDF problems that should be explained to the user."""

    user_message = "The PDF could not be processed."

    def __init__(self, message: str | None = None) -> None:
        self.user_message = message or self.user_message
        super().__init__(self.user_message)


class InvalidPdfError(PdfProcessingError):
    user_message = "The uploaded file is not a readable PDF."


class EncryptedPdfError(PdfProcessingError):
    user_message = "This PDF is password-protected. Remove the password and upload it again."


class PdfTooLargeError(PdfProcessingError):
    user_message = "This PDF has too many pages for the current limit."


class NoExtractableTextError(PdfProcessingError):
    user_message = (
        "No extractable text was found in this PDF. It may be a scanned image; "
        "OCR is not enabled in this version."
    )


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    page_number: int
    text: str
    section_heading: str | None = None


@dataclass(frozen=True, slots=True)
class PdfExtraction:
    pages: list[ExtractedPage]
    page_count: int
    title: str | None = None
    author: str | None = None

    @property
    def character_count(self) -> int:
        return sum(len(page.text) for page in self.pages)


_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}
_ZERO_WIDTH = re.compile("[\u200b-\u200d\u2060\ufeff]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_LINE_HYPHEN = re.compile(r"(?<=[A-Za-z])-\n(?=[a-z])")


def clean_page_text(text: str) -> str:
    """Normalise extracted page text into blank-line separated paragraphs."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for ligature, replacement in _LIGATURES.items():
        text = text.replace(ligature, replacement)
    text = _ZERO_WIDTH.sub("", text)
    text = text.replace("\xa0", " ").replace("\u2009", " ").replace("\u202f", " ")
    text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = _CONTROL.sub(" ", text)
    text = _LINE_HYPHEN.sub("", text)

    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n+", text):
        lines = [line.strip() for line in block.split("\n")]
        lines = [line for line in lines if line]
        if not lines:
            continue
        paragraph = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if paragraph:
            paragraphs.append(paragraph)
    return "\n\n".join(paragraphs)


def _toc_headings(doc: pymupdf.Document) -> dict[int, str]:
    headings: dict[int, str] = {}
    try:
        toc = doc.get_toc(simple=True)
    except Exception:  # pragma: no cover - defensive for unusual PDFs
        return headings
    for entry in toc or []:
        if len(entry) < 3:
            continue
        _level, title, page_number = entry[0], entry[1], entry[2]
        if not isinstance(title, str) or not isinstance(page_number, int):
            continue
        title = " ".join(title.split())[:MAX_HEADING_LENGTH]
        if title and page_number >= 1:
            headings[page_number] = title
    return headings


def _open_pdf(data: bytes) -> pymupdf.Document:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise InvalidPdfError() from exc
    return doc


def extract_pdf(data: bytes, *, max_pages: int) -> PdfExtraction:
    """Extract cleaned, page-aware text from a text-based PDF."""
    doc = _open_pdf(data)
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise EncryptedPdfError()
        if doc.page_count == 0:
            raise InvalidPdfError()
        if doc.page_count > max_pages:
            raise PdfTooLargeError(
                f"This PDF has {doc.page_count} pages; the current limit is {max_pages}."
            )

        headings = _toc_headings(doc)
        current_heading: str | None = None
        pages: list[ExtractedPage] = []
        for page_number in range(1, doc.page_count + 1):
            current_heading = headings.get(page_number, current_heading)
            try:
                raw = doc.load_page(page_number - 1).get_text("text", sort=True)
            except Exception as exc:
                logger.warning("Failed to extract page %s: %s", page_number, exc)
                raw = ""
            pages.append(
                ExtractedPage(
                    page_number=page_number,
                    text=clean_page_text(raw),
                    section_heading=current_heading,
                )
            )

        if sum(len(page.text) for page in pages) < MIN_EXTRACTABLE_CHARS:
            raise NoExtractableTextError()

        metadata = doc.metadata or {}
        title = (metadata.get("title") or "").strip()[:500] or None
        author = (metadata.get("author") or "").strip()[:300] or None
        return PdfExtraction(
            pages=pages, page_count=doc.page_count, title=title, author=author
        )
    finally:
        doc.close()


def extract_page_texts(data: bytes) -> list[ExtractedPage]:
    """Best-effort page text for the document viewer (no no-text check)."""
    doc = _open_pdf(data)
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise EncryptedPdfError()
        headings = _toc_headings(doc)
        current_heading: str | None = None
        pages: list[ExtractedPage] = []
        for page_number in range(1, doc.page_count + 1):
            current_heading = headings.get(page_number, current_heading)
            try:
                raw = doc.load_page(page_number - 1).get_text("text", sort=True)
            except Exception:
                raw = ""
            pages.append(
                ExtractedPage(
                    page_number=page_number,
                    text=clean_page_text(raw),
                    section_heading=current_heading,
                )
            )
        return pages
    finally:
        doc.close()