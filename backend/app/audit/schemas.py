"""Audit viewer response model."""

from datetime import datetime

from app.core.schemas import CamelModel


class AuditOut(CamelModel):
    id: int
    at: datetime
    actor_id: str
    action: str
    entity: str
    entity_id: str
    request_id: str | None = None
    before_json: dict | None = None
    after_json: dict | None = None
