from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, EmbedderDep, SessionDep
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.embeddings.base import EmbeddingError
from app.retrieval.service import count_ready_documents, resolve_search_scope, search_chunks
from app.schemas.search import SearchRequest, SearchResponse, SearchResult

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
def semantic_search(
    payload: SearchRequest,
    current_user: CurrentUser,
    db: SessionDep,
    embedder: EmbedderDep,
) -> SearchResponse:
    settings = get_settings()
    scope_ids, scope = resolve_search_scope(
        db,
        current_user.id,
        document_ids=payload.document_ids,
        collection_id=payload.collection_id,
    )
    top_k = min(payload.top_k or settings.retrieval_top_k, settings.max_retrieval_top_k)
    min_similarity = (
        payload.min_similarity
        if payload.min_similarity is not None
        else settings.effective_min_similarity
    )
    try:
        query_embedding = embedder.embed_query(payload.query)
    except EmbeddingError as exc:
        raise ServiceUnavailableError("The embedding model is not available.") from exc
    results = search_chunks(
        db,
        owner_id=current_user.id,
        document_ids=scope_ids,
        query_embedding=query_embedding,
        embedding_model=embedder.model_id,
        top_k=top_k,
        min_similarity=min_similarity,
    )
    return SearchResponse(
        query=payload.query,
        results=[
            SearchResult(
                chunk_id=result.chunk_id,
                document_id=result.document_id,
                document_title=result.document_title,
                page_start=result.page_start,
                page_end=result.page_end,
                section_heading=result.section_heading,
                content=result.content,
                similarity=result.similarity,
            )
            for result in results
        ],
        documents_searched=count_ready_documents(db, current_user.id, scope_ids),
        scope=scope,
        min_similarity=min_similarity,
        embedding_model=embedder.model_id,
    )
