from __future__ import annotations

from pydantic import BaseModel


class EmbeddingConfigOut(BaseModel):
    provider: str
    model: str
    dimension: int
    runs_locally: bool


class AIConfigOut(BaseModel):
    enabled: bool
    model: str
    provider: str
    sends_document_text: bool


class MetaResponse(BaseModel):
    app_name: str
    version: str
    environment: str
    embedding: EmbeddingConfigOut
    chunking: dict[str, int]
    retrieval: dict[str, float | int]
    upload_limits: dict[str, int]
    ai: AIConfigOut
    privacy_note: str
