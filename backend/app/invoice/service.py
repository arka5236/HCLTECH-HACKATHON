"""Invoice creation with the three-way match, and release of a held invoice.

The match compares each invoice line to its PO line (price, 1% tolerance) and to the quantity
actually received (0% tolerance), via the pure rule in ``app.rules.three_way_match``. The resulting
status (MATCHED / MATCHED_PARTIAL / ON_HOLD), variance and code-written hold reason are stored.
Amount is the invoiced subtotal plus GST. A held invoice can later be released by Finance, which
is audited.
"""

import re
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import InvoiceStatus
from app.core.errors import AppError
from app.core.ids import next_invoice_no
from app.invoice.models import Invoice, InvoiceLine
from app.invoice.schemas import InvoiceCreate
from app.purchase_order.models import PurchaseOrder, PurchaseOrderLine
from app.receipt.models import GoodsReceiptLine
from app.rules.gst import gst_amount
from app.rules.money import to_money
from app.rules.three_way_match import MatchLine, three_way_match


def _terms_days(payment_terms: str) -> int:
    m = re.search(r"(\d+)", payment_terms or "")
    return int(m.group(1)) if m else 30


def _received_for_po_line(db: Session, po_line_id: int) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(GoodsReceiptLine.qty_received), 0)).where(
            GoodsReceiptLine.po_line_id == po_line_id
        )
    ) or 0


def create_invoice(
    db: Session,
    po: PurchaseOrder,
    body: InvoiceCreate,
    actor_id: str,
    request_id: str | None = None,
) -> tuple[Invoice, list]:
    """Run the three-way match and persist the invoice. Returns ``(invoice, match results)``."""
    from app.audit.record import record

    po_lines: dict[str, PurchaseOrderLine] = {ln.sku: ln for ln in po.lines}

    match_lines: list[MatchLine] = []
    subtotal = Decimal("0")
    for line in body.lines:
        pol = po_lines.get(line.sku)
        if pol is None:
            raise AppError("sku_not_on_po", f"{line.sku} is not on PO {po.po_no}", status_code=422)
        match_lines.append(MatchLine(
            sku=line.sku,
            po_unit_price=pol.unit_price,
            invoice_unit_price=line.unit_price,
            ordered_qty=pol.qty_ordered,
            received_qty=_received_for_po_line(db, pol.id),
            invoiced_qty=line.quantity,
        ))
        subtotal += to_money(line.unit_price * line.quantity)

    result = three_way_match(match_lines)
    subtotal = to_money(subtotal)
    amount = to_money(subtotal + gst_amount(subtotal))

    issue = body.issue_date or date.today()
    due = issue + timedelta(days=_terms_days(po.payment_terms))

    inv = Invoice(
        invoice_no=body.invoice_no or next_invoice_no(db, date.today().year % 100),
        organization_id=po.organization_id,
        po_id=po.id,
        supplier_id=po.supplier_id,
        issue_date=issue,
        due_date=due,
        amount=amount,
        status=result.status,
        variance_pct=result.variance_pct,
        hold_reason=result.reason,
    )
    db.add(inv)
    db.flush()
    for line in body.lines:
        db.add(InvoiceLine(
            invoice_id=inv.id, sku=line.sku, quantity=line.quantity, unit_price=line.unit_price
        ))

    if result.status == InvoiceStatus.ON_HOLD:
        record(
            db, actor_id=actor_id, action="INVOICE_HELD", entity="invoice",
            entity_id=str(inv.id), organization_id=po.organization_id, request_id=request_id,
            after={"invoiceNo": inv.invoice_no, "poNo": po.po_no,
                   "variancePct": str(result.variance_pct), "reason": result.reason},
        )
    db.flush()
    return inv, result.lines


def release_invoice(
    db: Session, inv: Invoice, actor_id: str, request_id: str | None = None
) -> Invoice:
    """Release a held invoice (Finance). Only valid from ON_HOLD."""
    from app.audit.record import record

    if inv.status != InvoiceStatus.ON_HOLD:
        raise AppError("invalid_state", "Only an on-hold invoice can be released", status_code=409)
    before = {"status": inv.status, "holdReason": inv.hold_reason}
    inv.status = InvoiceStatus.MATCHED
    inv.hold_reason = None
    record(
        db, actor_id=actor_id, action="INVOICE_RELEASED", entity="invoice",
        entity_id=str(inv.id), organization_id=inv.organization_id, request_id=request_id,
        before=before, after={"status": inv.status, "invoiceNo": inv.invoice_no},
    )
    db.flush()
    return inv
