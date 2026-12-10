from __future__ import annotations

import uuid

from pydantic import BaseModel, Field, field_validator, model_validator


class SearchScope(BaseModel):
    document_ids: list[uuid.UUID] | None = None
    collection_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _single_scope(self) -> "SearchScope":
        if self.document_ids is not None and self.collection_id is not None:
            raise ValueError("Provide either document_ids or collection_id, not both")
        return self


class SearchRequest(SearchScope):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int | None = Field(default=None, ge=1, le=50)
    min_similarity: float | None = Field(default=None, ge=-1.0, le=1.0)

    @field_validator("query")
    @classmethod
    def _strip_query(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Query must contain at least two characters")
        return value


class SearchResult(BaseModel):
    chunk_id: int
    document_id: uuid.UUID
    document_title: str
    page_start: int
    page_end: int
    section_heading: str | None
    content: str
    similarity: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    documents_searched: int
    scope: str
    min_similarity: float
    embedding_model: str
