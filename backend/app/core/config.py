from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application configuration loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PaperTrail AI"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://papertrail:papertrail@localhost:5433/papertrail"
    secret_key: str = "dev-only-change-me-to-a-long-random-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    storage_dir: Path = PROJECT_DIR / "storage"
    max_upload_size_mb: int = 25
    max_pdf_pages: int = 300

    embedding_provider: str = "hash"
    embedding_model: str = "hash-ngrams-v1"
    embedding_dimension: int = 384
    embedding_cache_dir: Path | None = None

    chunk_max_chars: int = 1600
    chunk_overlap_chars: int = 200

    retrieval_top_k: int = 6
    # None selects a provider-aware floor (hash 0.2, fastembed 0.5). Similarity
    # scores are model-specific, so one universal cut-off does not transfer.
    retrieval_min_similarity: float | None = None
    max_retrieval_top_k: int = 20

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # OpenAI-compatible LLM endpoint. The FreeLLMAPI desktop gateway
    # exposes one at localhost:31415; any OpenAI-compatible server works.
    llm_api_key: str | None = None
    llm_base_url: str = "http://127.0.0.1:31415/v1"
    llm_model: str = "auto"
    llm_timeout_seconds: float = 120.0
    llm_max_output_tokens: int = 1400
    llm_temperature: float = 0.2
    # FreeLLMAPI can route to reasoning models. "none" keeps study-guide
    # generation fast and JSON-only. Set blank if your endpoint rejects it.
    llm_reasoning_effort: str | None = "none"

    @field_validator("storage_dir", "embedding_cache_dir", mode="before")
    @classmethod
    def _resolve_path(cls, value: object) -> object:
        if value in (None, ""):
            return None
        path = Path(str(value)).expanduser()
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @field_validator("embedding_provider")
    @classmethod
    def _normalise_provider(cls, value: str) -> str:
        provider = value.strip().lower()
        if provider not in {"hash", "fastembed", "sentence_transformers"}:
            raise ValueError(
                "EMBEDDING_PROVIDER must be one of: hash, fastembed, sentence_transformers"
            )
        return provider

    @model_validator(mode="after")
    def _validate_sizes(self) -> "Settings":
        if self.chunk_overlap_chars >= self.chunk_max_chars:
            raise ValueError("CHUNK_OVERLAP_CHARS must be smaller than CHUNK_MAX_CHARS")
        if self.embedding_dimension < 8:
            raise ValueError("EMBEDDING_DIMENSION must be at least 8")
        if self.retrieval_top_k > self.max_retrieval_top_k:
            raise ValueError("RETRIEVAL_TOP_K cannot exceed MAX_RETRIEVAL_TOP_K")
        if self.retrieval_min_similarity is not None and not (
            0.0 <= self.retrieval_min_similarity <= 1.0
        ):
            raise ValueError("RETRIEVAL_MIN_SIMILARITY must be between 0 and 1")
        return self

    @property
    def effective_min_similarity(self) -> float:
        if self.retrieval_min_similarity is not None:
            return self.retrieval_min_similarity
        return {
            "hash": 0.2,
            "fastembed": 0.5,
            "sentence_transformers": 0.5,
        }.get(self.embedding_provider, 0.2)

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def llm_ready(self) -> bool:
        return bool(self.llm_api_key and self.llm_base_url and self.llm_model)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_project_initials() -> str:
    return "".join(part[0] for part in get_settings().app_name.split()).upper()
