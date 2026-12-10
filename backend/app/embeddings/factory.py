from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.embeddings.base import EmbeddingProvider
from app.embeddings.fastembed_provider import FastEmbedProvider
from app.embeddings.hash import HashEmbeddingProvider
from app.embeddings.sentence_transformer_provider import SentenceTransformerProvider


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    provider = settings.embedding_provider
    if provider == "hash":
        return HashEmbeddingProvider(
            model_name=settings.embedding_model, dimension=settings.embedding_dimension
        )
    if provider == "fastembed":
        return FastEmbedProvider(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dimension,
            cache_dir=settings.embedding_cache_dir,
        )
    if provider == "sentence_transformers":
        return SentenceTransformerProvider(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dimension,
        )
    raise ValueError(f"Unsupported embedding provider: {provider}")


def reset_embedding_provider() -> None:
    get_embedding_provider.cache_clear()
