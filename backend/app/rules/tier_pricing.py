"""Volume-tier contract pricing.

A company's price for an SKU is a set of tiers, one row per ``(min_qty, unit_price)``. The
applicable unit price is the **highest tier whose ``min_qty`` is <= the line quantity** — exactly
the brief's rule. The tiers passed in are already the caller's own company's contract rows, read
from a contract valid on the order date; this function does not know about organizations or dates.

An SKU that is not on the company's contract list arrives here as an *empty* tier set, and we
raise :class:`OffContractError`. That is the code-side enforcement of "reject any SKU not in the
user's company contract list" — a fake or off-contract SKU can never be priced.
"""

from dataclasses import dataclass
from decimal import Decimal


class OffContractError(Exception):
    """Raised when an SKU has no applicable contract tier (off-contract / fake SKU)."""


@dataclass(frozen=True)
class Tier:
    """One contract price tier: this unit price applies from ``min_qty`` upward."""

    min_qty: int
    unit_price: Decimal


def unit_price(tiers: list[Tier], qty: int) -> Decimal:
    """Return the contract unit price for ``qty`` units.

    The winning tier is the one with the largest ``min_qty`` that is still <= ``qty``.
    Raises :class:`OffContractError` if no tier applies (empty tiers, or qty below the
    lowest tier), and ``ValueError`` for a non-positive quantity.
    """
    if qty < 1:
        raise ValueError(f"quantity must be >= 1, got {qty}")

    applicable = [t for t in tiers if t.min_qty <= qty]
    if not applicable:
        raise OffContractError(f"no contract tier applies to qty={qty}")

    best = max(applicable, key=lambda t: t.min_qty)
    return best.unit_price
