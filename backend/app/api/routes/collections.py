from __future__ import annotations

import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import delete, func, select

from app.api.deps import CurrentUser, SessionDep
from app.core.exceptions import NotFoundError
from app.models.collection import Collection, collection_documents
from app.models.document import Document
from app.schemas.collections import (
    CollectionCreate,
    CollectionDetail,
    CollectionDocumentRequest,
    CollectionOut,
    CollectionUpdate,
)
from app.schemas.documents import DocumentSummary
from app.services.collections import (
    add_documents_to_collection,
    count_documents,
    get_owned_collection,
)

router = APIRouter(prefix="/collections", tags=["collections"])


def _to_out(collection: Collection, count: int) -> CollectionOut:
    return CollectionOut(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        document_count=count,
        created_at=collection.created_at,
        updated_at=collection.updated_at,
    )


def _to_detail(collection: Collection, db: SessionDep) -> CollectionDetail:
    documents = [
        DocumentSummary.model_validate(document)
        for document in sorted(collection.documents, key=lambda doc: doc.created_at, reverse=True)
    ]
    return CollectionDetail(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        document_count=count_documents(db, collection.id),
        documents=documents,
        created_at=collection.created_at,
        updated_at=collection.updated_at,
    )


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(
    payload: CollectionCreate, current_user: CurrentUser, db: SessionDep
) -> CollectionOut:
    collection = Collection(
        owner_id=current_user.id,
        name=payload.name,
        description=payload.description,
    )
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return _to_out(collection, 0)


@router.get("", response_model=list[CollectionOut])
def list_collections(current_user: CurrentUser, db: SessionDep) -> list[CollectionOut]:
    counts = (
        select(
            collection_documents.c.collection_id.label("collection_id"),
            func.count(collection_documents.c.document_id).label("document_count"),
        )
        .group_by(collection_documents.c.collection_id)
        .subquery()
    )
    rows = db.execute(
        select(Collection, func.coalesce(counts.c.document_count, 0))
        .outerjoin(counts, counts.c.collection_id == Collection.id)
        .where(Collection.owner_id == current_user.id)
        .order_by(Collection.created_at.desc())
    ).all()
    return [_to_out(collection, int(count)) for collection, count in rows]


@router.get("/{collection_id}", response_model=CollectionDetail)
def get_collection(
    collection_id: uuid.UUID, current_user: CurrentUser, db: SessionDep
) -> CollectionDetail:
    collection = get_owned_collection(db, current_user.id, collection_id)
    return _to_detail(collection, db)


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: uuid.UUID,
    payload: CollectionUpdate,
    current_user: CurrentUser,
    db: SessionDep,
) -> CollectionOut:
    collection = get_owned_collection(db, current_user.id, collection_id)
    if payload.name is not None:
        collection.name = payload.name
    if payload.description is not None:
        collection.description = payload.description
    db.commit()
    db.refresh(collection)
    return _to_out(collection, count_documents(db, collection.id))


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    collection_id: uuid.UUID, current_user: CurrentUser, db: SessionDep
) -> Response:
    collection = get_owned_collection(db, current_user.id, collection_id)
    db.delete(collection)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{collection_id}/documents", response_model=CollectionDetail)
def add_documents(
    collection_id: uuid.UUID,
    payload: CollectionDocumentRequest,
    current_user: CurrentUser,
    db: SessionDep,
) -> CollectionDetail:
    collection = get_owned_collection(db, current_user.id, collection_id)
    add_documents_to_collection(db, current_user.id, collection, payload.document_ids)
    db.refresh(collection)
    return _to_detail(collection, db)


@router.delete(
    "/{collection_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_document(
    collection_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser,
    db: SessionDep,
) -> Response:
    get_owned_collection(db, current_user.id, collection_id)
    db.execute(
        delete(collection_documents).where(
            collection_documents.c.collection_id == collection_id,
            collection_documents.c.document_id == document_id,
        )
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
