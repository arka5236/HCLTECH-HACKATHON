"""Goods-receipt route (nested under a PO)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, require_role
from app.core.db import get_db
from app.core.enums import Role
from app.core.errors import AppError
from app.purchase_order.models import PurchaseOrder
from app.receipt.models import GoodsReceiptLine
from app.receipt.schemas import ReceiptCreate, ReceiptLineOut, ReceiptOut
from app.receipt.service import record_receipt

router = APIRouter(prefix="/api/v1/purchase-orders", tags=["goods-receipts"])

DbSession = Annotated[Session, Depends(get_db)]
ReceiverOnly = Annotated[object, Depends(require_role(Role.BUYER.value, Role.ADMIN.value))]


def _receipt_out(db: Session, grn, po: PurchaseOrder, replay: bool) -> ReceiptOut:
    po_lines = {ln.id: ln for ln in po.lines}
    lines = []
    for grl in grn.lines:
        pol = po_lines.get(grl.po_line_id)
        total = db.scalar(
            select(func.coalesce(func.sum(GoodsReceiptLine.qty_received), 0)).where(
                GoodsReceiptLine.po_line_id == grl.po_line_id
            )
        ) or 0
        ordered = pol.qty_ordered if pol else 0
        lines.append(ReceiptLineOut(
            po_line_id=grl.po_line_id, sku=grl.sku, qty_received=grl.qty_received,
            qty_damaged=grl.qty_damaged, total_received=total, qty_ordered=ordered,
            backorder=max(ordered - total, 0),
        ))
    return ReceiptOut(id=grn.id, grn_no=grn.grn_no, po_id=po.id, po_status=po.status,
                      idempotent_replay=replay, lines=lines)


@router.post("/{po_id}/receipts", response_model=ReceiptOut, status_code=201)
def create_receipt(
    po_id: int,
    body: ReceiptCreate,
    user: CurrentUser,
    db: DbSession,
    _: ReceiverOnly,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ReceiptOut:
    """Record a goods receipt. Pass an Idempotency-Key header to make retries safe."""
    po = db.get(PurchaseOrder, po_id)
    if po is None or po.organization_id != user.organization_id:
        raise AppError("not_found", "Purchase order not found", status_code=404)

    grn, replay = record_receipt(db, po, body, idempotency_key, str(user.user_id))
    db.commit()
    return _receipt_out(db, grn, po, replay)
