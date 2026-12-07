"""Human-readable business ID generators (REQ-…, PO-…, GRN-…, INV-…).

IDs are monotonic per prefix: the next number is ``max(existing numeric suffix) + 1``, so they
read naturally and never collide. The exact demo numbers depend on seed order (the historical
records are seeded with their canonical IDs; new ones continue the sequence).
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.invoice.models import Invoice
from app.purchase_order.models import PurchaseOrder
from app.receipt.models import GoodsReceipt
from app.requisition.models import Requisition

_DIGITS = re.compile(r"(\d+)(?!.*\d)")  # the last run of digits in the string


def _next_suffix(db: Session, column, width: int) -> str:
    rows = db.scalars(select(column)).all()
    highest = 0
    for value in rows:
        m = _DIGITS.search(value or "")
        if m:
            highest = max(highest, int(m.group(1)))
    return str(highest + 1).zfill(width)


def next_req_no(db: Session, year: int) -> str:
    return f"REQ-{year}-{_next_suffix(db, Requisition.req_no, 4)}"


def next_po_no(db: Session, org_code: str, year_2: int) -> str:
    # org_code like "MI-00418" -> short "MI"; PO-MI-26-00795
    short = org_code.split("-")[0]
    return f"PO-{short}-{year_2:02d}-{_next_suffix(db, PurchaseOrder.po_no, 5)}"


def next_grn_no(db: Session, year_2: int) -> str:
    return f"GRN-{year_2:02d}-{_next_suffix(db, GoodsReceipt.grn_no, 4)}"


def next_invoice_no(db: Session, year_2: int) -> str:
    return f"INV-{year_2:02d}-{_next_suffix(db, Invoice.invoice_no, 4)}"
