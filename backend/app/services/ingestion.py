from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.embeddings.base import EmbeddingError, EmbeddingProvider
from app.ingestion.chunking import chunk_pages
from app.ingestion.pdf import NoExtractableTextError, PdfProcessingError, extract_pdf
from app.models.chunk import DocumentChunk
from app.models.document import Document, ProcessingStatus

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 64


@dataclass(slots=True)
class IngestionResult:
    status: ProcessingStatus
    page_count: int | None
    chunk_count: int
    error: str | None = None


def ingest_document(
    db: Session,
    document: Document,
    data: bytes,
    *,
    embedder: EmbeddingProvider,
    settings: Settings,
) -> IngestionResult:
    """Extract, chunk, and embed a PDF, updating processing state with clear errors."""
    document_id = document.id
    document.processing_status = ProcessingStatus.processing
    document.processing_error = None
    db.commit()

    try:
        extraction = extract_pdf(data, max_pages=settings.max_pdf_pages)
        chunks = chunk_pages(
            extraction.pages,
            max_chars=settings.chunk_max_chars,
            overlap_chars=settings.chunk_overlap_chars,
        )
        if not chunks:
            raise NoExtractableTextError()

        vectors: list[list[float]] = []
        for start in range(0, len(chunks), EMBED_BATCH_SIZE):
            batch = chunks[start : start + EMBED_BATCH_SIZE]
            vectors.extend(embedder.embed_documents([chunk.content for chunk in batch]))
        if len(vectors) != len(chunks):
            raise EmbeddingError("Embedding count did not match chunk count")

        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
        db.add_all(
            [
                DocumentChunk(
                    document_id=document_id,
                    chunk_index=chunk.chunk_index,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    section_heading=chunk.section_heading,
                    content=chunk.content,
                    embedding=vector,
                    embedding_model=embedder.model_id,
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ]
        )
        document.page_count = extraction.page_count
        document.processing_status = ProcessingStatus.ready
        document.processing_error = None
        db.commit()
        return IngestionResult(
            status=ProcessingStatus.ready,
            page_count=extraction.page_count,
            chunk_count=len(chunks),
        )
    except (PdfProcessingError, EmbeddingError) as exc:
        db.rollback()
        failed = db.get(Document, document_id)
        if failed is None:  # pragma: no cover - document deleted concurrently
            raise
        if isinstance(exc, PdfProcessingError):
            message = exc.user_message
        else:
            message = "The document could not be embedded. Check the embedding model configuration."
            logger.exception("Embedding failed for document %s", document_id)
        failed.processing_status = ProcessingStatus.failed
        failed.processing_error = message
        db.commit()
        logger.warning("Ingestion failed for document %s: %s", document_id, message)
        return IngestionResult(
            status=ProcessingStatus.failed,
            page_count=failed.page_count,
            chunk_count=0,
            error=message,
        )
