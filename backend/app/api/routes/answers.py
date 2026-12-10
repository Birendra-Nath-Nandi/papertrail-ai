from __future__ import annotations

import time

from fastapi import APIRouter

from app.api.deps import CurrentUser, EmbedderDep, LLMDep, SessionDep
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.embeddings.base import EmbeddingError
from app.llm.service import (
    generate_answer,
    is_document_summary_question,
    is_question_generation_request,
    spread_sources,
)
from app.retrieval.service import (
    count_ready_documents,
    load_document_chunks,
    resolve_search_scope,
    search_chunks,
)
from app.schemas.answer import AnswerRequest, AnswerResponse, AnswerSource

router = APIRouter(tags=["answers"])


@router.post("/answer", response_model=AnswerResponse)
def generate_grounded_answer(
    payload: AnswerRequest,
    current_user: CurrentUser,
    db: SessionDep,
    embedder: EmbedderDep,
    llm: LLMDep,
) -> AnswerResponse:
    """Answer a question from the user's own library, with page citations."""
    started = time.perf_counter()
    settings = get_settings()
    scope_ids, scope = resolve_search_scope(
        db,
        current_user.id,
        document_ids=payload.document_ids,
        collection_id=payload.collection_id,
    )
    top_k = min(payload.top_k, settings.max_retrieval_top_k)

    whole_document_request = (
        len(scope_ids) == 1
        and (
            is_document_summary_question(payload.question)
            or is_question_generation_request(payload.question)
        )
    )
    if not scope_ids:
        results = []
    elif whole_document_request:
        results = spread_sources(
            load_document_chunks(
                db,
                owner_id=current_user.id,
                document_id=scope_ids[0],
                embedding_model=embedder.model_id,
            ),
            max(top_k, 10),
        )
    else:
        search_query = payload.question
        previous_questions = [
            turn.content for turn in payload.history if turn.role == "user"
        ]
        if previous_questions and len(payload.question.split()) < 9:
            search_query = f"{previous_questions[-1]} {payload.question}"
        try:
            query_embedding = embedder.embed_query(search_query)
        except EmbeddingError as exc:
            raise ServiceUnavailableError("The embedding model is not available.") from exc
        results = search_chunks(
            db,
            owner_id=current_user.id,
            document_ids=scope_ids,
            query_embedding=query_embedding,
            embedding_model=embedder.model_id,
            top_k=top_k,
            min_similarity=settings.effective_min_similarity,
        )

    draft = generate_answer(
        payload.question,
        results,
        llm,
        [(turn.role, turn.content) for turn in payload.history],
    )
    sources = [
        AnswerSource(
            index=index,
            chunk_id=result.chunk_id,
            document_id=result.document_id,
            document_title=result.document_title,
            page_start=result.page_start,
            page_end=result.page_end,
            section_heading=result.section_heading,
            content=result.content,
            similarity=result.similarity,
            cited=index in draft.cited_indices,
        )
        for index, result in enumerate(results, start=1)
    ]
    return AnswerResponse(
        question=payload.question,
        answer=draft.answer,
        sources=sources,
        documents_searched=count_ready_documents(db, current_user.id, scope_ids),
        scope=scope,
        model=draft.model,
        cited_source_count=len(draft.cited_indices),
        insufficient_evidence=draft.insufficient_evidence or not results,
        elapsed_ms=round((time.perf_counter() - started) * 1000),
    )
