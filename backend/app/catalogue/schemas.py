"""Catalogue response models."""

from app.core.schemas import CamelModel, Money


class TierOut(CamelModel):
    min_qty: int
    unit_price: Money


class CatalogueItemOut(CamelModel):
    sku: str
    name: str
    category: str | None = None
    specifications: str | None = None
    list_price: Money
    stock: int
    lead_time_days: int
    on_contract: bool
    unit_price: Money | None = None  # the caller's contract price at the requested qty
    tiers: list[TierOut] = []
    expiring_soon: bool = False
