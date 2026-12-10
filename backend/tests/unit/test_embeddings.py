from __future__ import annotations

import math

from app.embeddings.hash import HashEmbeddingProvider


def test_dimension_and_normalisation() -> None:
    embedder = HashEmbeddingProvider(dimension=64)
    vectors = embedder.embed_documents(["retrieval augmented generation", ""])
    assert len(vectors) == 2
    assert all(len(vector) == 64 for vector in vectors)
    norm = math.sqrt(sum(value * value for value in vectors[0]))
    assert abs(norm - 1.0) < 1e-6
    assert all(value == 0 for value in vectors[1])


def test_deterministic_and_case_insensitive() -> None:
    embedder = HashEmbeddingProvider(dimension=64)
    first = embedder.embed_query("Transformers use Self Attention")
    second = embedder.embed_query("transformers use self attention")
    assert first == second
    assert first == HashEmbeddingProvider(dimension=64).embed_query(
        "transformers use self attention"
    )


def test_related_texts_score_higher_than_unrelated() -> None:
    embedder = HashEmbeddingProvider(dimension=256)
    document_vector = embedder.embed_query(
        "gradient descent optimizes neural network parameters on training data"
    )
    related = embedder.embed_query("optimizing neural network parameters with gradient descent")
    unrelated = embedder.embed_query("the history of renaissance painting in florence")
    related_score = sum(a * b for a, b in zip(document_vector, related, strict=True))
    unrelated_score = sum(a * b for a, b in zip(document_vector, unrelated, strict=True))
    assert related_score > unrelated_score


def test_model_id_includes_provider_and_model() -> None:
    assert HashEmbeddingProvider().model_id == "hash:hash-ngrams-v1"
