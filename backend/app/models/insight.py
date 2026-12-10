from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class DocumentInsight(Base, TimestampMixin):
    """Cached AI study guide for one document."""

    __tablename__ = "document_insights"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    key_questions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source_pages: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
