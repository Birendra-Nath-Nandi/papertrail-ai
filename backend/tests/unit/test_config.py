import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "embedding_provider": "hash",
        "embedding_model": "hash-ngrams-v1",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_similarity_floor_is_provider_aware() -> None:
    assert make_settings(embedding_provider="hash").effective_min_similarity == 0.2
    assert make_settings(embedding_provider="fastembed").effective_min_similarity == 0.5
    assert make_settings(embedding_provider="sentence_transformers").effective_min_similarity == 0.5


def test_explicit_similarity_floor_wins() -> None:
    settings = make_settings(embedding_provider="fastembed", retrieval_min_similarity=0.45)
    assert settings.effective_min_similarity == 0.45


def test_similarity_floor_must_be_a_fraction() -> None:
    with pytest.raises(ValidationError):
        make_settings(retrieval_min_similarity=1.5)
