"""Catalogue read logic — company-scoped pricing.

Products are a shared master, but the *price* is the caller's own contract price. Contract rows
are filtered to the caller's organization and to tiers valid today, so one company can never see
another's price (acceptance §4). Off-contract products are returned with ``on_contract=False`` and
no unit price.
"""

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalogue.models import Product
from app.catalogue.schemas import CatalogueItemOut, TierOut
from app.contract.models import ContractPrice
from app.rules.contract_validity import contract_validity
from app.rules.tier_pricing import OffContractError, Tier, unit_price


def catalogue_for_org(db: Session, org_id: int, qty: int, today: date) -> list[CatalogueItemOut]:
    """Build the catalogue for one organization at a given quantity."""
    rows = db.scalars(
        select(ContractPrice).where(
            ContractPrice.organization_id == org_id,
            ContractPrice.valid_from <= today,
            ContractPrice.valid_to >= today,
        )
    ).all()

    tiers_by_sku: dict[str, list[ContractPrice]] = defaultdict(list)
    earliest_expiry: dict[str, date] = {}
    for row in rows:
        tiers_by_sku[row.sku].append(row)
        earliest_expiry[row.sku] = min(earliest_expiry.get(row.sku, row.valid_to), row.valid_to)

    items: list[CatalogueItemOut] = []
    for product in db.scalars(select(Product).order_by(Product.sku)).all():
        price_rows = sorted(tiers_by_sku.get(product.sku, []), key=lambda r: r.min_qty)
        tiers = [Tier(min_qty=r.min_qty, unit_price=r.unit_price) for r in price_rows]
        on_contract = bool(tiers)

        price = None
        if on_contract:
            try:
                price = unit_price(tiers, qty)
            except OffContractError:
                price = None  # qty below the lowest tier (shouldn't happen: tiers start at 1)

        expiring = False
        if on_contract:
            v = contract_validity(price_rows[0].valid_from, earliest_expiry[product.sku], today)
            expiring = v.expiring_soon

        items.append(CatalogueItemOut(
            sku=product.sku,
            name=product.name,
            category=product.category,
            specifications=product.specifications,
            list_price=product.list_price,
            stock=product.stock,
            lead_time_days=product.lead_time_days,
            on_contract=on_contract,
            unit_price=price,
            tiers=[TierOut(min_qty=r.min_qty, unit_price=r.unit_price) for r in price_rows],
            expiring_soon=expiring,
        ))
    return items
