from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from sqlalchemy import select, text

from app.api.deps import CurrentUser, EmbedderDep, LLMDep, SessionDep
from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnprocessableError
from app.llm.service import generate_insights, spread_sources
from app.models.document import ProcessingStatus
from app.models.insight import DocumentInsight
from app.retrieval.service import load_document_chunks
from app.schemas.answer import DocumentInsightsResponse
from app.services.documents import get_owned_document

router = APIRouter(prefix="/documents", tags=["insights"])


@router.post("/{document_id}/insights", response_model=DocumentInsightsResponse)
def document_insights(
    document_id: uuid.UUID,
    current_user: CurrentUser,
    db: SessionDep,
    embedder: EmbedderDep,
    llm: LLMDep,
    refresh: bool = Query(default=False),
) -> DocumentInsightsResponse:
    """Return a cached AI study guide, generating it from the paper on first use."""
    document = get_owned_document(db, current_user.id, document_id)
    # Serialize study-guide generation for this document: two tabs can open the
    # same paper at once, and both would otherwise try to insert the same row.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"insights:{document_id}"},
    )
    cached = db.scalar(
        select(DocumentInsight).where(DocumentInsight.document_id == document_id)
    )
    if cached is not None and not refresh:
        db.commit()
        return _response(cached, cached=True)

    if document.processing_status != ProcessingStatus.ready:
        raise ConflictError("This document is still being processed.")
    settings = get_settings()
    chunks = load_document_chunks(
        db,
        owner_id=current_user.id,
        document_id=document_id,
        embedding_model=embedder.model_id,
    )
    if not chunks:
        raise UnprocessableError("No indexed text is available for this document.")
    selected = spread_sources(chunks, 14)
    draft = generate_insights(document.title, selected, llm)
    source_pages = sorted({source.page_start for source in selected})

    if cached is None:
        insight = DocumentInsight(
            document_id=document_id,
            summary=draft.summary,
            key_points=draft.key_points,
            key_questions=draft.key_questions,
            source_pages=source_pages,
            model=draft.model,
        )
        db.add(insight)
    else:
        insight = cached
        insight.summary = draft.summary
        insight.key_points = draft.key_points
        insight.key_questions = draft.key_questions
        insight.source_pages = source_pages
        insight.model = draft.model
    db.commit()
    db.refresh(insight)
    return _response(insight, cached=False)


def _response(insight: DocumentInsight, *, cached: bool) -> DocumentInsightsResponse:
    return DocumentInsightsResponse(
        document_id=insight.document_id,
        summary=insight.summary,
        key_points=list(insight.key_points or []),
        key_questions=list(insight.key_questions or []),
        source_pages=list(insight.source_pages or []),
        model=insight.model,
        generated_at=insight.updated_at,
        cached=cached,
    )
