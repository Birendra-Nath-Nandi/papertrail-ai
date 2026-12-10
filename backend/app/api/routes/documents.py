from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, EmbedderDep, SessionDep, StorageDep
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.ingestion.pdf import PdfProcessingError, extract_page_texts
from app.models.document import Document, ProcessingStatus
from app.schemas.documents import (
    DocumentListResponse,
    DocumentOut,
    DocumentPagesResponse,
    DocumentUpdate,
    PageText,
)
from app.services.documents import delete_owned_document, get_owned_document, list_owned_documents
from app.services.ingestion import ingest_document
from app.services.storage import StorageError
from app.services.validation import title_from_filename, validate_pdf_upload

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: Annotated[UploadFile, File(description="A text-based PDF")],
    current_user: CurrentUser,
    db: SessionDep,
    embedder: EmbedderDep,
    storage: StorageDep,
    title: Annotated[str | None, Form(max_length=500)] = None,
) -> DocumentOut:
    settings = get_settings()
    declared_size = getattr(file, "size", None)
    data = file.file.read(settings.max_upload_size_bytes + 1)
    filename = validate_pdf_upload(
        filename=file.filename,
        content_type=file.content_type,
        data=data,
        declared_size=declared_size,
        max_size_bytes=settings.max_upload_size_bytes,
    )
    clean_title = (title or "").strip() or title_from_filename(filename)
    if len(clean_title) > 500:
        raise UnprocessableError("The document title is too long.")

    document_id = uuid.uuid4()
    storage_key = storage.storage_key_for(current_user.id, document_id)
    try:
        storage.save_pdf(current_user.id, document_id, data)
    except StorageError as exc:
        raise UnprocessableError(str(exc)) from exc

    document = Document(
        id=document_id,
        owner_id=current_user.id,
        title=clean_title,
        original_filename=filename,
        storage_key=storage_key,
        mime_type="application/pdf",
        file_size_bytes=len(data),
        processing_status=ProcessingStatus.uploaded,
    )
    db.add(document)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise

    ingest_document(db, document, data, embedder=embedder, settings=settings)
    refreshed = db.get(Document, document_id)
    if refreshed is None:  # pragma: no cover - deleted concurrently
        raise NotFoundError("Document not found.")
    return DocumentOut.model_validate(refreshed)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    current_user: CurrentUser,
    db: SessionDep,
    q: Annotated[str | None, Query(max_length=200, description="Title or filename search")] = None,
    processing_status: Annotated[ProcessingStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentListResponse:
    documents, total = list_owned_documents(
        db,
        current_user.id,
        query=q,
        status=processing_status.value if processing_status else None,
        limit=limit,
        offset=offset,
    )
    return DocumentListResponse(
        items=[DocumentOut.model_validate(document) for document in documents],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: uuid.UUID, current_user: CurrentUser, db: SessionDep
) -> DocumentOut:
    document = get_owned_document(db, current_user.id, document_id)
    return DocumentOut.model_validate(document)


@router.get("/{document_id}/pages", response_model=DocumentPagesResponse)
def get_document_pages(
    document_id: uuid.UUID, current_user: CurrentUser, db: SessionDep, storage: StorageDep
) -> DocumentPagesResponse:
    document = get_owned_document(db, current_user.id, document_id)
    try:
        data = storage.read_bytes(document.storage_key)
        pages = extract_page_texts(data)
    except StorageError as exc:
        raise NotFoundError("The stored PDF is missing.") from exc
    except PdfProcessingError as exc:
        raise UnprocessableError(exc.user_message) from exc
    return DocumentPagesResponse(
        document_id=document.id,
        title=document.title,
        page_count=document.page_count,
        pages=[PageText(page_number=page.page_number, text=page.text) for page in pages],
    )


@router.get("/{document_id}/file")
def download_document(
    document_id: uuid.UUID, current_user: CurrentUser, db: SessionDep, storage: StorageDep
):
    document = get_owned_document(db, current_user.id, document_id)
    try:
        path = storage.path_for(document.storage_key)
    except StorageError as exc:
        raise NotFoundError("The stored PDF is missing.") from exc
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=document.original_filename,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    current_user: CurrentUser,
    db: SessionDep,
) -> DocumentOut:
    document = get_owned_document(db, current_user.id, document_id)
    document.title = payload.title
    db.commit()
    db.refresh(document)
    return DocumentOut.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, current_user: CurrentUser, db: SessionDep, storage: StorageDep
) -> Response:
    storage_key = delete_owned_document(db, current_user.id, document_id)
    storage.delete(storage_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/reprocess", response_model=DocumentOut)
def reprocess_document(
    document_id: uuid.UUID,
    current_user: CurrentUser,
    db: SessionDep,
    embedder: EmbedderDep,
    storage: StorageDep,
) -> DocumentOut:
    document = get_owned_document(db, current_user.id, document_id)
    if document.processing_status == ProcessingStatus.processing:
        raise ConflictError("This document is already being processed.")
    try:
        data = storage.read_bytes(document.storage_key)
    except StorageError as exc:
        raise NotFoundError("The stored PDF is missing.") from exc
    ingest_document(db, document, data, embedder=embedder, settings=get_settings())
    refreshed = db.get(Document, document_id)
    if refreshed is None:  # pragma: no cover
        raise NotFoundError("Document not found.")
    return DocumentOut.model_validate(refreshed)
