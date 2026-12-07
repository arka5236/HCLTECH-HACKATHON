"""RAG and AI-audit models.

- ``KnowledgeDocument``: one row per document version (NULL organization = applies to all).
- ``DocumentChunk``: a section-sized piece with its embedding (pgvector) and JSONB metadata for
  filter-first retrieval (HNSW cosine + GIN metadata indexes added in the migration).
- ``AiInteraction``: audit of every AI-A/AI-B call (masked input, sources, output, confidence).
"""

from datetime import date

from pgvector.sqlalchemy import Vector
from sqlalchemy import Date, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.db import Base, TimestampMixin
from app.core.enums import DocumentStatus


class KnowledgeDocument(Base, TimestampMixin):
    __tablename__ = "knowledge_document"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    doc_type: Mapped[str] = mapped_column(String(40))  # Policy, Contract, Procedure, Manual
    version: Mapped[str] = mapped_column(String(20))
    effective_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # NULL organization_id = global document ("All").
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organization.id"), nullable=True, index=True
    )
    # audience: Buyer / Approver / Finance / Staff / All
    audience: Mapped[str] = mapped_column(String(40), default="All")
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.APPROVED)
    source_file: Mapped[str | None] = mapped_column(String(200), nullable=True)


class DocumentChunk(Base, TimestampMixin):
    __tablename__ = "document_chunk"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_document.id"), index=True)
    section: Mapped[str | None] = mapped_column(String(200), nullable=True)
    chunk_text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.embedding_storage_dim), nullable=True
    )
    token_count: Mapped[int | None] = mapped_column(nullable=True)
    # Denormalized filter metadata: org_id, audience, doc_id, section, version, status, dates.
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)


class AiInteraction(Base, TimestampMixin):
    __tablename__ = "ai_interaction"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organization.id"), nullable=True, index=True
    )
    module: Mapped[str] = mapped_column(String(10))  # AI_A / AI_B
    question_masked: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    sources: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(10), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(nullable=True)

    __table_args__ = (Index("ix_aiinteraction_org_module", "organization_id", "module"),)
