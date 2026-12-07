"""The single audit entry point: ``record(...)``.

Every important business event is written here, **inside the same transaction as the change it
describes** — if the business write rolls back, so does its audit row, and vice versa. PII is
masked before the row is built. Each row is hash-chained: ``row_hash = sha256(prev_hash + canonical
row)`` where ``prev_hash`` is the previous row's hash, so any later tampering (even if the
append-only trigger were bypassed) breaks the chain and is detectable.

``record`` only adds to the session; the caller commits, so the audit row shares the business
transaction's fate.
"""

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.masking import mask_pii
from app.audit.models import AuditLog
from app.core.middleware import current_request_id


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def record(
    db: Session,
    *,
    actor_id: str,
    action: str,
    entity: str,
    entity_id: str,
    organization_id: int | None = None,
    before: dict | None = None,
    after: dict | None = None,
    request_id: str | None = None,
) -> AuditLog:
    """Add a hash-chained, PII-masked audit row to ``db`` (not committed here)."""
    masked_before = mask_pii(before) if before is not None else None
    masked_after = mask_pii(after) if after is not None else None
    rid = request_id if request_id is not None else current_request_id()

    prev_hash = db.scalar(select(AuditLog.row_hash).order_by(AuditLog.id.desc()).limit(1))

    body: dict[str, Any] = {
        "actor_id": actor_id,
        "action": action,
        "entity": entity,
        "entity_id": entity_id,
        "organization_id": organization_id,
        "before": masked_before,
        "after": masked_after,
        "request_id": rid,
    }
    row_hash = hashlib.sha256(f"{prev_hash or ''}{_canonical(body)}".encode()).hexdigest()

    row = AuditLog(
        organization_id=organization_id,
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        before_json=masked_before,
        after_json=masked_after,
        request_id=rid,
        prev_hash=prev_hash,
        row_hash=row_hash,
    )
    db.add(row)
    return row
