"""Requisition and RequisitionLine.

Totals (subtotal, GST, total) are always computed on the server and stored here; never from
the client. ``has_off_contract`` drives the Procurement-manager step in the approval route.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import RequisitionStatus


class Requisition(Base, TimestampMixin):
    __tablename__ = "requisition"

    id: Mapped[int] = mapped_column(primary_key=True)
    req_no: Mapped[str] = mapped_column(String(30), unique=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    cost_center_id: Mapped[int] = mapped_column(ForeignKey("cost_center.id"))
    delivery_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    required_by: Mapped[date | None] = mapped_column(Date, nullable=True)
    justification: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=RequisitionStatus.DRAFT, index=True)
    subtotal: Mapped[Decimal] = money_column(default=Decimal("0"))
    gst: Mapped[Decimal] = money_column(default=Decimal("0"))
    total: Mapped[Decimal] = money_column(default=Decimal("0"))
    has_off_contract: Mapped[bool] = mapped_column(default=False)

    lines: Mapped[list["RequisitionLine"]] = relationship(
        back_populates="requisition", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_requisition_org_status", "organization_id", "status"),)


class RequisitionLine(Base, TimestampMixin):
    __tablename__ = "requisition_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisition_id: Mapped[int] = mapped_column(ForeignKey("requisition.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40))
    quantity: Mapped[int] = mapped_column()
    unit_price: Mapped[Decimal] = money_column()
    line_total: Mapped[Decimal] = money_column()
    delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    requisition: Mapped["Requisition"] = relationship(back_populates="lines")
