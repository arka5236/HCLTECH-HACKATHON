"""Audit viewer — Admin/Finance only, filterable, JSON or CSV export.

Scoped to the caller's organization. The stored before/after JSON is already PII-masked at write
time, so nothing here needs further redaction.
"""

import csv
import io
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.models import AuditLog
from app.audit.schemas import AuditOut
from app.auth.deps import CurrentUser, require_role
from app.core.db import get_db
from app.core.enums import Role
from app.core.pagination import Page, PageParamsDep, paginate

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])

DbSession = Annotated[Session, Depends(get_db)]
AuditViewer = Annotated[object, Depends(require_role(Role.ADMIN.value, Role.FINANCE.value))]


def _filtered(org_id: int, entity: str | None, action: str | None, entity_id: str | None):
    stmt = select(AuditLog).where(AuditLog.organization_id == org_id)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return stmt.order_by(AuditLog.id.desc())


@router.get("", response_model=Page[AuditOut])
def list_audit(
    user: CurrentUser,
    db: DbSession,
    params: PageParamsDep,
    _: AuditViewer,
    entity: Annotated[str | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    entity_id: Annotated[str | None, Query(alias="entityId")] = None,
) -> Page[AuditOut]:
    """Paginated, filterable audit trail for the caller's organization."""
    stmt = _filtered(user.organization_id, entity, action, entity_id)
    rows, total, total_pages = paginate(db, stmt, params)
    return Page[AuditOut](
        items=[AuditOut.model_validate(r, from_attributes=True) for r in rows],
        page=params.page, page_size=params.page_size, total=total, total_pages=total_pages,
    )


@router.get("/export")
def export_csv(
    user: CurrentUser,
    db: DbSession,
    _: AuditViewer,
    entity: Annotated[str | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    entity_id: Annotated[str | None, Query(alias="entityId")] = None,
) -> StreamingResponse:
    """Export the (masked) audit trail as CSV."""
    rows = db.scalars(_filtered(user.organization_id, entity, action, entity_id)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "at", "actor_id", "action", "entity", "entity_id",
                     "request_id", "before", "after"])
    for r in rows:
        writer.writerow([
            r.id, r.at.isoformat() if r.at else "", r.actor_id, r.action, r.entity, r.entity_id,
            r.request_id or "",
            json.dumps(r.before_json) if r.before_json else "",
            json.dumps(r.after_json) if r.after_json else "",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit.csv"},
    )
