from __future__ import annotations

from pathlib import PurePosixPath, PureWindowsPath

from app.core.exceptions import FileTooLargeError, UnprocessableError, UnsupportedFileError

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
    "binary/octet-stream",
    "",
}
PDF_MAGIC = b"%PDF-"
PDF_SIGNATURE_SCAN_BYTES = 1024


def sanitise_filename(filename: str | None) -> str:
    """Return a display-only filename without paths or control characters."""
    raw = (filename or "").strip()
    raw = raw.replace("\\", "/")
    name = PurePosixPath(raw).name or PureWindowsPath(raw).name
    name = "".join(char for char in name if char.isprintable())
    name = name.strip().strip(".")
    if not name:
        name = "document.pdf"
    if len(name) > 500:
        stem, dot, suffix = name.rpartition(".")
        name = (stem[: 500 - len(suffix) - 1] + "." + suffix) if dot else name[:500]
    return name


def validate_pdf_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    declared_size: int | None,
    max_size_bytes: int,
) -> str:
    """Validate extension, MIME type, size, and PDF signature; return safe filename."""
    name = sanitise_filename(filename)
    if not name.lower().endswith(".pdf"):
        raise UnsupportedFileError("Only PDF files are supported.")

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_CONTENT_TYPES:
        raise UnsupportedFileError("The file must be uploaded as a PDF.")

    if not data:
        raise UnprocessableError("The uploaded file is empty.")
    if len(data) > max_size_bytes or (declared_size or 0) > max_size_bytes:
        limit_mb = max_size_bytes // (1024 * 1024)
        raise FileTooLargeError(f"PDFs must be smaller than {limit_mb} MB.")

    if PDF_MAGIC not in data[:PDF_SIGNATURE_SCAN_BYTES]:
        raise UnprocessableError("The file does not look like a valid PDF.")
    return name


def title_from_filename(filename: str) -> str:
    name = sanitise_filename(filename)
    stem = name[:-4] if name.lower().endswith(".pdf") else name
    words = stem.replace("_", " ").replace("-", " ").split()
    # Capitalise plain words but keep acronyms such as BERT or GPT-4 intact.
    title = " ".join(
        word if not word.islower() else word[:1].upper() + word[1:] for word in words
    )
    return (title[:500] or "Untitled document").strip()
