from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.models.document import Document, ProcessingStatus
from app.services.collections import owned_document_ids, resolve_collection_document_ids


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk_id: int
    document_id: uuid.UUID
    document_title: str
    page_start: int
    page_end: int
    section_heading: str | None
    content: str
    similarity: float


def resolve_search_scope(
    db: Session,
    owner_id: uuid.UUID,
    *,
    document_ids: list[uuid.UUID] | None,
    collection_id: uuid.UUID | None,
) -> tuple[list[uuid.UUID], str]:
    """Resolve the request scope to documents owned by this user."""
    if collection_id is not None:
        _collection, ids = resolve_collection_document_ids(db, owner_id, collection_id)
        return ids, "collection"
    if document_ids is not None:
        return owned_document_ids(db, owner_id, document_ids), "documents"
    ids = list(
        db.scalars(select(Document.id).where(Document.owner_id == owner_id))
    )
    return ids, "workspace"


def count_ready_documents(
    db: Session, owner_id: uuid.UUID, document_ids: list[uuid.UUID]
) -> int:
    if not document_ids:
        return 0
    return (
        db.scalar(
            select(func.count())
            .select_from(Document)
            .where(
                Document.owner_id == owner_id,
                Document.processing_status == ProcessingStatus.ready,
                Document.id.in_(document_ids),
            )
        )
        or 0
    )


def load_document_chunks(
    db: Session,
    *,
    owner_id: uuid.UUID,
    document_id: uuid.UUID,
    embedding_model: str,
) -> list[RetrievedChunk]:
    """Load every indexed chunk for one document, in reading order.

    Used for whole-document tasks such as summaries and study guides, where
    similarity search would only surface a narrow slice of the paper.
    """
    rows = db.execute(
        select(DocumentChunk, Document.title)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            Document.owner_id == owner_id,
            Document.id == document_id,
            Document.processing_status == ProcessingStatus.ready,
            DocumentChunk.embedding_model == embedding_model,
        )
        .order_by(DocumentChunk.page_start, DocumentChunk.chunk_index)
    ).all()
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_title=title,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            section_heading=chunk.section_heading,
            content=chunk.content,
            similarity=1.0,
        )
        for chunk, title in rows
    ]


def search_chunks(
    db: Session,
    *,
    owner_id: uuid.UUID,
    document_ids: list[uuid.UUID],
    query_embedding: list[float],
    embedding_model: str,
    top_k: int,
    min_similarity: float,
) -> list[RetrievedChunk]:
    """Cosine-similarity search restricted to owned, ready, same-model chunks."""
    if not document_ids or top_k <= 0:
        return []
    distance = DocumentChunk.embedding.cosine_distance(query_embedding)
    rows = db.execute(
        select(DocumentChunk, Document.title, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            Document.owner_id == owner_id,
            Document.processing_status == ProcessingStatus.ready,
            DocumentChunk.embedding_model == embedding_model,
            DocumentChunk.document_id.in_(document_ids),
        )
        .order_by(distance)
        .limit(top_k)
    ).all()

    results: list[RetrievedChunk] = []
    for chunk, document_title, distance_value in rows:
        similarity = 1.0 - float(distance_value)
        if similarity < min_similarity:
            continue
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_title=document_title,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                section_heading=chunk.section_heading,
                content=chunk.content,
                similarity=round(similarity, 6),
            )
        )
    return results
