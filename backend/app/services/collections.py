from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.collection import Collection, collection_documents
from app.models.document import Document


def get_owned_collection(
    db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID
) -> Collection:
    collection = db.scalar(
        select(Collection).where(
            Collection.id == collection_id,
            Collection.owner_id == owner_id,
        )
    )
    if collection is None:
        raise NotFoundError("Collection not found.")
    return collection


def count_documents(db: Session, collection_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(collection_documents)
            .where(collection_documents.c.collection_id == collection_id)
        )
        or 0
    )


def resolve_collection_document_ids(
    db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID
) -> tuple[Collection, list[uuid.UUID]]:
    collection = get_owned_collection(db, owner_id, collection_id)
    ids = list(
        db.scalars(
            select(collection_documents.c.document_id).where(
                collection_documents.c.collection_id == collection_id
            )
        )
    )
    return collection, ids


def owned_document_ids(
    db: Session, owner_id: uuid.UUID, document_ids: list[uuid.UUID]
) -> list[uuid.UUID]:
    unique_ids = list(dict.fromkeys(document_ids))
    if not unique_ids:
        return []
    found = set(
        db.scalars(
            select(Document.id).where(
                Document.owner_id == owner_id,
                Document.id.in_(unique_ids),
            )
        )
    )
    missing = [document_id for document_id in unique_ids if document_id not in found]
    if missing:
        raise NotFoundError("One or more documents were not found.")
    return unique_ids


def add_documents_to_collection(
    db: Session, owner_id: uuid.UUID, collection: Collection, document_ids: list[uuid.UUID]
) -> None:
    owned_document_ids(db, owner_id, document_ids)
    existing = set(db.scalars(
        select(collection_documents.c.document_id).where(
            collection_documents.c.collection_id == collection.id
        )
    ))
    for document_id in document_ids:
        if document_id not in existing:
            db.execute(
                collection_documents.insert().values(
                    collection_id=collection.id, document_id=document_id
                )
            )
    db.commit()
