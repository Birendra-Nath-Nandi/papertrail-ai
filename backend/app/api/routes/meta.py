from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from app import __version__
from app.api.deps import SessionDep
from app.core.config import get_settings
from app.schemas.health import HealthResponse
from app.schemas.meta import AIConfigOut, EmbeddingConfigOut, MetaResponse

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=MetaResponse)
def get_meta() -> MetaResponse:
    settings = get_settings()
    runs_locally = settings.embedding_provider in {"hash", "fastembed", "sentence_transformers"}
    embedding_note = (
        "Embeddings are generated locally; document text is not sent to an embedding API."
        if runs_locally
        else "Document text is sent to an external embedding provider."
    )
    ai_enabled = settings.llm_ready
    ai_provider = (
        "FreeLLMAPI"
        if "31415" in settings.llm_base_url or "freellmapi" in settings.llm_base_url
        else "OpenAI-compatible"
    )
    privacy_note = embedding_note
    if ai_enabled:
        privacy_note += (
            " When you ask a question or generate a study guide, your question and the "
            "retrieved passages are sent to the configured LLM "
            f"({settings.llm_model}); a whole-paper summary sends the paper's extracted "
            "text up to the context limit. The original PDF and page images stay on "
            "this server."
        )
    return MetaResponse(
        app_name=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        embedding=EmbeddingConfigOut(
            provider=settings.embedding_provider,
            model=settings.embedding_model,
            dimension=settings.embedding_dimension,
            runs_locally=runs_locally,
        ),
        chunking={
            "max_chars": settings.chunk_max_chars,
            "overlap_chars": settings.chunk_overlap_chars,
        },
        retrieval={
            "top_k": settings.retrieval_top_k,
            "min_similarity": settings.effective_min_similarity,
        },
        upload_limits={
            "max_size_mb": settings.max_upload_size_mb,
            "max_pages": settings.max_pdf_pages,
        },
        ai=AIConfigOut(
            enabled=ai_enabled,
            model=settings.llm_model,
            provider=ai_provider,
            sends_document_text=ai_enabled,
        ),
        privacy_note=privacy_note,
    )


@router.get("/health/live", response_model=HealthResponse)
def liveness() -> HealthResponse:
    return HealthResponse(
        status="ok", service=get_settings().app_name, version=__version__
    )


@router.get("/health/ready", response_model=HealthResponse)
def readiness(db: SessionDep) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
        has_vector = db.scalar(
            text("SELECT COUNT(*) FROM pg_extension WHERE extname = 'vector'")
        )
    except Exception as exc:  # pragma: no cover - depends on database availability
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not ready.",
        ) from exc
    if not has_vector:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="pgvector extension is not installed.",
        )
    return HealthResponse(
        status="ok", service=get_settings().app_name, version=__version__, database="ok"
    )
