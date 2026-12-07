"""GoodsReceipt and GoodsReceiptLine.

Backorder = qty_ordered - sum(qty_received). Received cannot exceed ordered (enforced in code).
Idempotency: one goods receipt per (po_id, idempotency_key).
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin


class GoodsReceipt(Base, TimestampMixin):
    __tablename__ = "goods_receipt"

    id: Mapped[int] = mapped_column(primary_key=True)
    grn_no: Mapped[str] = mapped_column(String(30), unique=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    po_id: Mapped[int] = mapped_column(ForeignKey("purchase_order.id"), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lines: Mapped[list["GoodsReceiptLine"]] = relationship(
        back_populates="goods_receipt", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("po_id", "idempotency_key", name="uq_grn_po_idempotency"),
    )


class GoodsReceiptLine(Base, TimestampMixin):
    __tablename__ = "goods_receipt_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    goods_receipt_id: Mapped[int] = mapped_column(ForeignKey("goods_receipt.id"), index=True)
    po_line_id: Mapped[int] = mapped_column(ForeignKey("purchase_order_line.id"))
    sku: Mapped[str] = mapped_column(String(40))
    qty_received: Mapped[int] = mapped_column(default=0)
    qty_damaged: Mapped[int] = mapped_column(default=0)

    goods_receipt: Mapped["GoodsReceipt"] = relationship(back_populates="lines")
