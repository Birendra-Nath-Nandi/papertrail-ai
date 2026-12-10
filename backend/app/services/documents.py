from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.document import Document


def get_owned_document(db: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id,
        )
    )
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def list_owned_documents(
    db: Session,
    owner_id: uuid.UUID,
    *,
    query: str | None = None,
    status: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Document], int]:
    conditions = [Document.owner_id == owner_id]
    if query:
        pattern = f"%{query.strip()}%"
        conditions.append(
            or_(Document.title.ilike(pattern), Document.original_filename.ilike(pattern))
        )
    if status:
        conditions.append(Document.processing_status == status)
    total = db.scalar(select(func.count()).select_from(Document).where(*conditions)) or 0
    documents = list(
        db.scalars(
            select(Document)
            .where(*conditions)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return documents, total


def delete_owned_document(db: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> str:
    document = get_owned_document(db, owner_id, document_id)
    storage_key = document.storage_key
    db.delete(document)
    db.commit()
    return storage_key
