"""Supplier and Product.

Products are shared across companies (one master catalogue). The *price* a company sees comes from
``ContractPrice`` (per organization, per quantity tier), never from the product row.
"""

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, money_column


class Supplier(Base, TimestampMixin):
    __tablename__ = "supplier"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(default=7)


class Product(Base, TimestampMixin):
    __tablename__ = "product"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    specifications: Mapped[str | None] = mapped_column(String(500), nullable=True)
    list_price: Mapped[Decimal] = money_column()
    stock: Mapped[int] = mapped_column(default=0)
    lead_time_days: Mapped[int] = mapped_column(default=7)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", index=True)
