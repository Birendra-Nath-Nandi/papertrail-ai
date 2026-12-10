from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingError(RuntimeError):
    """Raised when an embedding provider cannot create vectors."""


class EmbeddingProvider(ABC):
    """Interface shared by document and query embedding backends."""

    provider_name: str
    model_name: str
    dimension: int

    @property
    def model_id(self) -> str:
        """Stable identifier stored with chunks to keep search spaces separate."""
        return f"{self.provider_name}:{self.model_name}"

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        ...

    def _validate(self, vectors: list[list[float]]) -> list[list[float]]:
        for vector in vectors:
            if len(vector) != self.dimension:
                raise EmbeddingError(
                    f"Embedding provider {self.model_id} returned dimension "
                    f"{len(vector)} but configured dimension is {self.dimension}"
                )
        return vectors
