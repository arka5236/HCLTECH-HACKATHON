"""Goods-receipt recording.

Received quantity can never exceed ordered (checked in code against the cumulative receipts for
each PO line). Recording is idempotent per ``(po_id, Idempotency-Key)``: replaying the same key
returns the original GRN instead of creating a duplicate. The PO status is recomputed from
cumulative receipts (ISSUED → PARTLY_RECEIVED → RECEIVED). Writes a ``GRN_RECORDED`` audit row.
"""

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import PurchaseOrderStatus
from app.core.errors import AppError
from app.core.ids import next_grn_no
from app.purchase_order.models import PurchaseOrder
from app.receipt.models import GoodsReceipt, GoodsReceiptLine
from app.receipt.schemas import ReceiptCreate


def _received_so_far(db: Session, po_line_id: int) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(GoodsReceiptLine.qty_received), 0)).where(
            GoodsReceiptLine.po_line_id == po_line_id
        )
    ) or 0


def record_receipt(
    db: Session,
    po: PurchaseOrder,
    body: ReceiptCreate,
    idempotency_key: str | None,
    actor_id: str,
    request_id: str | None = None,
) -> tuple[GoodsReceipt, bool]:
    """Create a GRN (or replay an existing one). Returns ``(grn, was_replay)``."""
    from app.audit.record import record

    if idempotency_key:
        existing = db.scalar(
            select(GoodsReceipt).where(
                GoodsReceipt.po_id == po.id,
                GoodsReceipt.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing, True

    po_lines = {ln.id: ln for ln in po.lines}

    # Validate everything before writing anything.
    for line in body.lines:
        pol = po_lines.get(line.po_line_id)
        if pol is None:
            raise AppError("invalid_po_line", f"PO line {line.po_line_id} not on this PO",
                           status_code=422)
        if _received_so_far(db, pol.id) + line.qty_received > pol.qty_ordered:
            raise AppError(
                "over_receipt",
                f"{pol.sku}: received would exceed ordered {pol.qty_ordered}",
                status_code=409,
            )

    grn = GoodsReceipt(
        grn_no=next_grn_no(db, date.today().year % 100),
        organization_id=po.organization_id,
        po_id=po.id,
        idempotency_key=idempotency_key,
        received_at=datetime.now(UTC),
    )
    db.add(grn)
    db.flush()
    for line in body.lines:
        pol = po_lines[line.po_line_id]
        db.add(GoodsReceiptLine(
            goods_receipt_id=grn.id, po_line_id=pol.id, sku=pol.sku,
            qty_received=line.qty_received, qty_damaged=line.qty_damaged,
        ))
    db.flush()

    # Recompute PO status from cumulative receipts.
    fully = True
    any_received = False
    for pol in po.lines:
        got = _received_so_far(db, pol.id)
        any_received = any_received or got > 0
        fully = fully and got >= pol.qty_ordered
    po.status = (
        PurchaseOrderStatus.RECEIVED if fully
        else PurchaseOrderStatus.PARTLY_RECEIVED if any_received
        else PurchaseOrderStatus.ISSUED
    )

    record(
        db, actor_id=actor_id, action="GRN_RECORDED", entity="goods_receipt",
        entity_id=str(grn.id), organization_id=po.organization_id, request_id=request_id,
        after={"grnNo": grn.grn_no, "poNo": po.po_no, "poStatus": po.status},
    )
    return grn, False
