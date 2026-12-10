from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

from app.embeddings.base import EmbeddingError, EmbeddingProvider

logger = logging.getLogger(__name__)


class FastEmbedProvider(EmbeddingProvider):
    """Local ONNX embeddings via fastembed (no data leaves the machine)."""

    provider_name = "fastembed"

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        dimension: int = 384,
        cache_dir: Path | None = None,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.cache_dir = cache_dir
        self._model: Any | None = None
        self._lock = threading.Lock()

    def _get_model(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from fastembed import TextEmbedding
                    except ImportError as exc:  # pragma: no cover - optional dependency
                        raise EmbeddingError(
                            "fastembed is not installed. Install it or set "
                            "EMBEDDING_PROVIDER=hash for offline development."
                        ) from exc
                    kwargs: dict[str, Any] = {"model_name": self.model_name}
                    if self.cache_dir is not None:
                        kwargs["cache_dir"] = str(self.cache_dir)
                    try:
                        self._model = TextEmbedding(**kwargs)
                    except Exception as exc:  # pragma: no cover - depends on network
                        raise EmbeddingError(
                            f"Could not load fastembed model {self.model_name!r}: {exc}"
                        ) from exc
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_model()
        try:
            vectors = [list(map(float, vector)) for vector in model.embed(texts, batch_size=32)]
        except Exception as exc:  # pragma: no cover - depends on installed model
            raise EmbeddingError(f"Embedding generation failed: {exc}") from exc
        return self._validate(vectors)

    def embed_query(self, text: str) -> list[float]:
        model = self._get_model()
        try:
            vectors = [list(map(float, vector)) for vector in model.query_embed([text])]
        except Exception as exc:  # pragma: no cover
            raise EmbeddingError(f"Query embedding failed: {exc}") from exc
        return self._validate(vectors)[0]
