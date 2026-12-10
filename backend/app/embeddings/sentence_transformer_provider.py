from __future__ import annotations

import threading
from typing import Any

from app.embeddings.base import EmbeddingError, EmbeddingProvider


class SentenceTransformerProvider(EmbeddingProvider):
    """Local sentence-transformers embeddings (optional heavyweight install)."""

    provider_name = "sentence_transformers"

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", dimension: int = 384) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model: Any | None = None
        self._lock = threading.Lock()

    def _get_model(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                    except ImportError as exc:  # pragma: no cover - optional dependency
                        raise EmbeddingError(
                            "sentence-transformers is not installed."
                        ) from exc
                    try:
                        self._model = SentenceTransformer(self.model_name)
                    except Exception as exc:  # pragma: no cover
                        raise EmbeddingError(
                            f"Could not load {self.model_name}: {exc}"
                        ) from exc
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._get_model().encode(
            texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False
        )
        return self._validate([list(map(float, vector)) for vector in vectors])

    def embed_query(self, text: str) -> list[float]:
        vector = self._get_model().encode(
            [text], normalize_embeddings=True, show_progress_bar=False
        )[0]
        return self._validate([list(map(float, vector))])[0]
