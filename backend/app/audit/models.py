"""AuditLog — append-only business audit trail.

Written inside the same transaction as the business change (Phase 4). PII is masked before write.
Append-only is enforced in the migration (a trigger raises on UPDATE/DELETE + REVOKE),
with an optional hash chain (prev_hash -> row_hash) for tamper-evidence.
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    organization_id: Mapped[int | None] = mapped_column(nullable=True)
    actor_id: Mapped[str] = mapped_column(String(40))  # user id, or 'system' / 'agent'
    action: Mapped[str] = mapped_column(String(50))
    entity: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(String(50))
    before_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    row_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        Index("ix_audit_org_entity", "organization_id", "entity", "entity_id", "at"),
    )
