from __future__ import annotations

import pytest

from app.core.exceptions import FileTooLargeError, UnprocessableError, UnsupportedFileError
from app.services.validation import (
    sanitise_filename,
    title_from_filename,
    validate_pdf_upload,
)

VALID_PDF = b"%PDF-1.7\n..."


def test_valid_pdf_passes() -> None:
    name = validate_pdf_upload(
        filename="paper.pdf",
        content_type="application/pdf",
        data=VALID_PDF,
        declared_size=len(VALID_PDF),
        max_size_bytes=1024,
    )
    assert name == "paper.pdf"


def test_wrong_extension_is_rejected() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_pdf_upload(
            filename="notes.txt",
            content_type="text/plain",
            data=VALID_PDF,
            declared_size=None,
            max_size_bytes=1024,
        )


def test_wrong_mime_type_is_rejected() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_pdf_upload(
            filename="paper.pdf",
            content_type="text/html",
            data=VALID_PDF,
            declared_size=None,
            max_size_bytes=1024,
        )


def test_fake_pdf_signature_is_rejected() -> None:
    with pytest.raises(UnprocessableError):
        validate_pdf_upload(
            filename="paper.pdf",
            content_type="application/pdf",
            data=b"not really a pdf",
            declared_size=None,
            max_size_bytes=1024,
        )


def test_size_limit_is_enforced() -> None:
    with pytest.raises(FileTooLargeError):
        validate_pdf_upload(
            filename="paper.pdf",
            content_type="application/pdf",
            data=VALID_PDF,
            declared_size=len(VALID_PDF),
            max_size_bytes=4,
        )


def test_empty_file_is_rejected() -> None:
    with pytest.raises(UnprocessableError):
        validate_pdf_upload(
            filename="paper.pdf",
            content_type="application/pdf",
            data=b"",
            declared_size=0,
            max_size_bytes=1024,
        )


def test_filename_paths_are_stripped() -> None:
    assert sanitise_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitise_filename("C:\\Users\\me\\Paper.PDF") == "Paper.PDF"
    assert sanitise_filename(None) == "document.pdf"


def test_title_from_filename() -> None:
    assert title_from_filename("attention-is-all-you-need.pdf") == "Attention Is All You Need"
    assert title_from_filename("BERT_pretraining.pdf") == "BERT Pretraining"
