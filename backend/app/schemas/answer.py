from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.search import SearchScope


class AnswerHistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)


class AnswerRequest(SearchScope):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=6, ge=3, le=12)
    history: list[AnswerHistoryTurn] = Field(default_factory=list, max_length=8)

    @field_validator("question")
    @classmethod
    def _strip_question(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Ask a question with at least two characters")
        return value


class AnswerSource(BaseModel):
    index: int
    chunk_id: int
    document_id: uuid.UUID
    document_title: str
    page_start: int
    page_end: int
    section_heading: str | None
    content: str
    similarity: float
    cited: bool


class AnswerResponse(BaseModel):
    question: str
    answer: str
    sources: list[AnswerSource]
    documents_searched: int
    scope: str
    model: str
    cited_source_count: int
    insufficient_evidence: bool
    elapsed_ms: int


class DocumentInsightsResponse(BaseModel):
    document_id: uuid.UUID
    summary: str
    key_points: list[str]
    key_questions: list[str]
    source_pages: list[int]
    model: str
    generated_at: datetime
    cached: bool
