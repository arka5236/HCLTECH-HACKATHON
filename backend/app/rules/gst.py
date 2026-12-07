"""GST and order totals.

GST is a single authoritative rate from configuration (18%). It is applied to the ex-GST
subtotal to get the tax and gross total. Budget checks (see :mod:`app.rules.budget`) use the
**ex-GST** value, per the brief.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.config import settings
from app.rules.money import to_money
from app.rules.tier_pricing import Tier, unit_price


@dataclass(frozen=True)
class OrderLine:
    """A priced requisition/PO line: contract tiers for an SKU plus the ordered quantity."""

    sku: str
    tiers: list[Tier]
    qty: int


@dataclass(frozen=True)
class PricedLine:
    """A line after pricing: the chosen unit price and its ex-GST extended total."""

    sku: str
    qty: int
    unit_price: Decimal
    line_total: Decimal


@dataclass(frozen=True)
class OrderTotals:
    """Fully computed order money: ex-GST subtotal, GST amount and gross total."""

    lines: list[PricedLine]
    subtotal: Decimal  # ex-GST
    gst: Decimal
    total: Decimal  # incl GST


def gst_amount(subtotal_ex_gst: Decimal, rate: Decimal | None = None) -> Decimal:
    """GST payable on an ex-GST subtotal, rounded to paise."""
    rate = settings.gst_rate if rate is None else rate
    return to_money(subtotal_ex_gst * rate)


def price_order(lines: list[OrderLine], rate: Decimal | None = None) -> OrderTotals:
    """Price every line at its contract tier and compute subtotal, GST and gross total.

    Each line total is ``unit_price * qty``; the subtotal is their sum; GST is applied once to
    the subtotal (not per line) to avoid compounding rounding. All money is quantized to paise.
    """
    priced: list[PricedLine] = []
    subtotal = Decimal("0")
    for line in lines:
        up = unit_price(line.tiers, line.qty)
        line_total = to_money(up * line.qty)
        subtotal += line_total
        priced.append(PricedLine(sku=line.sku, qty=line.qty, unit_price=up, line_total=line_total))

    subtotal = to_money(subtotal)
    gst = gst_amount(subtotal, rate)
    total = to_money(subtotal + gst)
    return OrderTotals(lines=priced, subtotal=subtotal, gst=gst, total=total)
