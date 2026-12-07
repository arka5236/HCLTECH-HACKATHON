"""PurchaseOrder and PurchaseOrderLine.

One PO per requisition (unique constraint = idempotency: a double-click never creates a second PO).
Issued POs change only in status.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import PurchaseOrderStatus


class PurchaseOrder(Base, TimestampMixin):
    __tablename__ = "purchase_order"

    id: Mapped[int] = mapped_column(primary_key=True)
    po_no: Mapped[str] = mapped_column(String(30), unique=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    requisition_id: Mapped[int] = mapped_column(ForeignKey("requisition.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("supplier.id"))
    status: Mapped[str] = mapped_column(String(20), default=PurchaseOrderStatus.ISSUED, index=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(20), default="Net 30")

    lines: Mapped[list["PurchaseOrderLine"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )

    # One PO per requisition — the core idempotency guard for PO creation.
    __table_args__ = (UniqueConstraint("requisition_id", name="uq_po_requisition"),)


class PurchaseOrderLine(Base, TimestampMixin):
    __tablename__ = "purchase_order_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(ForeignKey("purchase_order.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40))
    qty_ordered: Mapped[int] = mapped_column()
    unit_price: Mapped[Decimal] = money_column()
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="lines")

    __table_args__ = (Index("ix_poline_po", "purchase_order_id"),)
