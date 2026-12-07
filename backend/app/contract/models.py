"""Contract and ContractPrice.

``ContractPrice`` has one row per (company, sku, tier). This is how each company gets its own
price, and how volume tiers work: the applicable unit price is the highest tier whose ``min_qty`` is
<= the line quantity, read only from a contract valid on the order date.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import ContractStatus


class Contract(Base, TimestampMixin):
    __tablename__ = "contract"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("supplier.id"))
    contract_no: Mapped[str] = mapped_column(String(40), unique=True)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date] = mapped_column(Date)
    payment_terms: Mapped[str] = mapped_column(String(20), default="Net 30")
    status: Mapped[str] = mapped_column(String(20), default=ContractStatus.ACTIVE)


class ContractPrice(Base, TimestampMixin):
    __tablename__ = "contract_price"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contract.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40))
    min_qty: Mapped[int] = mapped_column()
    unit_price: Mapped[Decimal] = money_column()
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date] = mapped_column(Date)

    __table_args__ = (Index("ix_contractprice_org_sku_qty", "organization_id", "sku", "min_qty"),)
