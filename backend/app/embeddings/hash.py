from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

from app.embeddings.base import EmbeddingProvider

_TOKEN = re.compile(r"[a-z0-9]+")


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic hashing/ngram embedder for offline development and tests.

    This is deliberately *not* a semantic model. It keeps the pipeline
    runnable without model downloads and makes tests reproducible, but real
    retrieval quality requires a trained embedding model.
    """

    provider_name = "hash"

    def __init__(self, model_name: str = "hash-ngrams-v1", dimension: int = 384) -> None:
        if dimension < 8:
            raise ValueError("dimension must be at least 8")
        self.model_name = model_name
        self.dimension = dimension

    @staticmethod
    def _features(text: str) -> Counter[str]:
        tokens = _TOKEN.findall(text.lower())
        features: Counter[str] = Counter(tokens)
        for left, right in zip(tokens, tokens[1:], strict=False):
            features[f"{left} {right}"] += 1
        return features

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for feature, count in self._features(text).items():
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "little")
            index = value % self.dimension
            sign = 1.0 if (value >> 63) & 1 == 0 else -1.0
            weight = 1.0 + math.log(count)
            if " " in feature:
                weight *= 0.5
            vector[index] += sign * weight
        norm = math.sqrt(sum(component * component for component in vector))
        if norm == 0:
            return vector
        return [component / norm for component in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._validate([self._embed(text) for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._validate([self._embed(text)])[0]
