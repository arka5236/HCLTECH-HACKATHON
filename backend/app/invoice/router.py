"""Invoice routes: create (with three-way match), release, list, get."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, require_role
from app.core.db import get_db
from app.core.enums import Role
from app.core.errors import AppError
from app.core.pagination import Page, PageParamsDep, paginate
from app.invoice.models import Invoice
from app.invoice.schemas import InvoiceCreate, InvoiceOut, MatchLineOut
from app.invoice.service import create_invoice, release_invoice
from app.purchase_order.models import PurchaseOrder

router = APIRouter(prefix="/api/v1", tags=["invoices"])

DbSession = Annotated[Session, Depends(get_db)]
FinanceOnly = Annotated[object, Depends(require_role(Role.FINANCE.value, Role.ADMIN.value))]


def _invoice_out(inv: Invoice, match_lines=None) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id, invoice_no=inv.invoice_no, po_id=inv.po_id, status=inv.status,
        amount=inv.amount, variance_pct=inv.variance_pct, hold_reason=inv.hold_reason,
        due_date=inv.due_date,
        match_lines=[
            MatchLineOut(sku=m.sku, variance_pct=m.variance_pct, price_ok=m.price_ok,
                         over_invoiced=m.over_invoiced, fully_received=m.fully_received)
            for m in (match_lines or [])
        ],
    )


@router.post("/purchase-orders/{po_id}/invoices", response_model=InvoiceOut, status_code=201)
def post_invoice(
    po_id: int, body: InvoiceCreate, user: CurrentUser, db: DbSession, _: FinanceOnly
) -> InvoiceOut:
    """Submit a supplier invoice; the three-way match sets its status in code."""
    po = db.get(PurchaseOrder, po_id)
    if po is None or po.organization_id != user.organization_id:
        raise AppError("not_found", "Purchase order not found", status_code=404)
    inv, match_lines = create_invoice(db, po, body, str(user.user_id))
    db.commit()
    return _invoice_out(inv, match_lines)


@router.post("/invoices/{invoice_id}/release", response_model=InvoiceOut)
def release(invoice_id: int, user: CurrentUser, db: DbSession, _: FinanceOnly) -> InvoiceOut:
    """Release a held invoice for payment (Finance)."""
    inv = db.get(Invoice, invoice_id)
    if inv is None or inv.organization_id != user.organization_id:
        raise AppError("not_found", "Invoice not found", status_code=404)
    release_invoice(db, inv, str(user.user_id))
    db.commit()
    return _invoice_out(inv)


@router.get("/invoices", response_model=Page[InvoiceOut])
def list_invoices(user: CurrentUser, db: DbSession, params: PageParamsDep) -> Page[InvoiceOut]:
    stmt = (
        select(Invoice)
        .where(Invoice.organization_id == user.organization_id)
        .order_by(Invoice.id.desc())
    )
    rows, total, total_pages = paginate(db, stmt, params)
    return Page[InvoiceOut](
        items=[_invoice_out(inv) for inv in rows],
        page=params.page, page_size=params.page_size, total=total, total_pages=total_pages,
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, user: CurrentUser, db: DbSession) -> InvoiceOut:
    inv = db.get(Invoice, invoice_id)
    if inv is None or inv.organization_id != user.organization_id:
        raise AppError("not_found", "Invoice not found", status_code=404)
    return _invoice_out(inv)
