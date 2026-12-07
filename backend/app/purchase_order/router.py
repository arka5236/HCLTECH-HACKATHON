"""Purchase-order read routes (POs are created by approval, not posted directly)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser
from app.core.db import get_db
from app.core.errors import AppError
from app.core.pagination import Page, PageParamsDep, paginate
from app.purchase_order.models import PurchaseOrder
from app.purchase_order.schemas import PurchaseOrderOut

router = APIRouter(prefix="/api/v1/purchase-orders", tags=["purchase-orders"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=Page[PurchaseOrderOut])
def list_pos(user: CurrentUser, db: DbSession, params: PageParamsDep) -> Page[PurchaseOrderOut]:
    stmt = (
        select(PurchaseOrder)
        .where(PurchaseOrder.organization_id == user.organization_id)
        .order_by(PurchaseOrder.id.desc())
    )
    rows, total, total_pages = paginate(db, stmt, params)
    return Page[PurchaseOrderOut](
        items=[PurchaseOrderOut.model_validate(r, from_attributes=True) for r in rows],
        page=params.page, page_size=params.page_size, total=total, total_pages=total_pages,
    )


@router.get("/{po_id}", response_model=PurchaseOrderOut)
def get_po(po_id: int, user: CurrentUser, db: DbSession) -> PurchaseOrderOut:
    po = db.get(PurchaseOrder, po_id)
    if po is None or po.organization_id != user.organization_id:
        raise AppError("not_found", "Purchase order not found", status_code=404)
    return PurchaseOrderOut.model_validate(po, from_attributes=True)
