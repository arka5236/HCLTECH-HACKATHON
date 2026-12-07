"""Invoice request/response models."""

from datetime import date

from pydantic import Field

from app.core.schemas import CamelModel, Money


class InvoiceLineIn(CamelModel):
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1)
    unit_price: Money


class InvoiceCreate(CamelModel):
    invoice_no: str | None = None
    issue_date: date | None = None
    lines: list[InvoiceLineIn] = Field(min_length=1)


class MatchLineOut(CamelModel):
    sku: str
    variance_pct: Money
    price_ok: bool
    over_invoiced: bool
    fully_received: bool


class InvoiceOut(CamelModel):
    id: int
    invoice_no: str
    po_id: int
    status: str
    amount: Money
    variance_pct: Money | None = None
    hold_reason: str | None = None
    due_date: date
    match_lines: list[MatchLineOut] = []
