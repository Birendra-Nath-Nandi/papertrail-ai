from __future__ import annotations

import pymupdf
import pytest

from app.ingestion.pdf import (
    EncryptedPdfError,
    InvalidPdfError,
    NoExtractableTextError,
    PdfTooLargeError,
    clean_page_text,
    extract_page_texts,
    extract_pdf,
)
from tests.helpers import make_pdf


def test_extracts_pages_and_toc_headings() -> None:
    data = make_pdf(
        [
            "Introduction to transformers. Self attention is the key mechanism.",
            "Methods section. We train on a large corpus of text.",
            "Results section. The model improves translation quality.",
        ],
        title="A Study of Transformers",
        toc=[[1, "Introduction", 1], [1, "Methods", 2], [1, "Results", 3]],
    )
    extraction = extract_pdf(data, max_pages=10)
    assert extraction.page_count == 3
    assert extraction.title == "A Study of Transformers"
    assert len(extraction.pages) == 3
    assert "Self attention" in extraction.pages[0].text
    assert extraction.pages[1].section_heading == "Methods"
    assert extraction.pages[2].section_heading == "Results"


def test_no_text_pdf_is_reported_as_scanned() -> None:
    data = make_pdf(["", ""])
    with pytest.raises(NoExtractableTextError) as excinfo:
        extract_pdf(data, max_pages=10)
    assert "scanned" in excinfo.value.user_message.lower()


def test_page_limit_is_enforced() -> None:
    data = make_pdf(["First page text with enough content.", "Second page text."])
    with pytest.raises(PdfTooLargeError):
        extract_pdf(data, max_pages=1)


def test_invalid_pdf_is_rejected() -> None:
    with pytest.raises(InvalidPdfError):
        extract_pdf(b"this is not a pdf", max_pages=10)


def test_encrypted_pdf_is_detected() -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Secret content for the encrypted PDF.")
    data = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret")
    document.close()
    with pytest.raises(EncryptedPdfError):
        extract_pdf(data, max_pages=10)


def test_page_texts_do_not_raise_for_blank_documents() -> None:
    data = make_pdf(["", ""])
    pages = extract_page_texts(data)
    assert [page.page_number for page in pages] == [1, 2]


def test_clean_text_reflows_lines_and_ligatures() -> None:
    raw = "Hello\nworld\n\nSecond   paragraph\nwith ﬁligature\n\n"
    cleaned = clean_page_text(raw)
    assert cleaned == "Hello world\n\nSecond paragraph with filigature"
