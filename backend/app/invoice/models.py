"""Invoice and InvoiceLine.

The three-way match (PO vs GRN vs invoice) is computed in code (Phase 2/4). ``status`` and
``variance_pct`` store the result; ``hold_reason`` explains an ON_HOLD. ``amount`` is incl GST
including GST. Due date is derived from the PO/contract payment terms.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import InvoiceStatus


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoice"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_no: Mapped[str] = mapped_column(String(30), unique=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    po_id: Mapped[int] = mapped_column(ForeignKey("purchase_order.id"), index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("supplier.id"))
    issue_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = money_column()  # total incl GST
    status: Mapped[str] = mapped_column(String(20), default=InvoiceStatus.MATCHED, index=True)
    variance_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 3), nullable=True)
    hold_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)

    lines: Mapped[list["InvoiceLine"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_invoice_org_status", "organization_id", "status"),)


class InvoiceLine(Base, TimestampMixin):
    __tablename__ = "invoice_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40))
    quantity: Mapped[int] = mapped_column()
    unit_price: Mapped[Decimal] = money_column()

    invoice: Mapped["Invoice"] = relationship(back_populates="lines")
