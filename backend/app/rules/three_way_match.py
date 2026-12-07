"""Three-way match: PO vs goods receipt vs invoice.

Tolerances from the brief: **price 1%**, **quantity 0%**. For each matched line we compare the
invoice unit price to the PO unit price and the invoiced quantity to the quantity actually
received. The outcome:

* **ON_HOLD** — any line's price variance exceeds 1% (e.g. INV-26-7742: dock billed ₹7,650 vs
  contract ₹7,500 = +2.0%), or more is invoiced than was received.
* **MATCHED_PARTIAL** — prices fine and nothing over-invoiced, but some line was only partly
  received (delivery still open).
* **MATCHED** — prices fine and every line fully received and invoiced.

The reason string is written by code and is what Phase 4 stores in ``invoice.hold_reason`` and
the audit trail. No LLM is involved in deciding whether an invoice is payable.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.enums import InvoiceStatus
from app.rules.money import to_pct

PRICE_TOLERANCE = Decimal("0.01")  # 1%
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class MatchLine:
    """One SKU across the three documents."""

    sku: str
    po_unit_price: Decimal
    invoice_unit_price: Decimal
    ordered_qty: int
    received_qty: int
    invoiced_qty: int


@dataclass(frozen=True)
class LineMatch:
    """Per-line result: signed price variance as a percentage, plus flags."""

    sku: str
    variance_pct: Decimal
    price_ok: bool
    over_invoiced: bool
    fully_received: bool


@dataclass(frozen=True)
class MatchResult:
    """Overall invoice outcome. ``variance_pct`` is the largest absolute line variance."""

    status: InvoiceStatus
    variance_pct: Decimal
    reason: str | None
    lines: list[LineMatch]


def _line_variance_pct(po_price: Decimal, invoice_price: Decimal) -> Decimal:
    """Signed price variance as a percentage of the PO price, to 3 dp."""
    if po_price == 0:
        return Decimal("0.000")
    return to_pct((invoice_price - po_price) / po_price * HUNDRED)


def three_way_match(lines: list[MatchLine]) -> MatchResult:
    """Run the three-way match over all lines and return the invoice status + reason."""
    results: list[LineMatch] = []
    max_abs_variance = Decimal("0.000")
    hold_reasons: list[str] = []
    any_partial = False

    for ln in lines:
        variance = _line_variance_pct(ln.po_unit_price, ln.invoice_unit_price)
        if abs(variance) > max_abs_variance:
            max_abs_variance = abs(variance)

        # Price tolerance is 1%; compare the absolute difference to 1% of the PO price.
        price_delta = abs(ln.invoice_unit_price - ln.po_unit_price)
        price_ok = price_delta <= PRICE_TOLERANCE * ln.po_unit_price
        over_invoiced = ln.invoiced_qty > ln.received_qty
        fully_received = ln.received_qty >= ln.ordered_qty

        if not price_ok:
            hold_reasons.append(
                f"{ln.sku}: price {ln.invoice_unit_price} vs PO {ln.po_unit_price} "
                f"({variance:+}% > 1% tolerance)"
            )
        if over_invoiced:
            hold_reasons.append(
                f"{ln.sku}: invoiced {ln.invoiced_qty} exceeds received {ln.received_qty}"
            )
        if price_ok and not over_invoiced and not fully_received:
            any_partial = True

        results.append(
            LineMatch(
                sku=ln.sku,
                variance_pct=variance,
                price_ok=price_ok,
                over_invoiced=over_invoiced,
                fully_received=fully_received,
            )
        )

    if hold_reasons:
        status = InvoiceStatus.ON_HOLD
        reason = "; ".join(hold_reasons)
    elif any_partial:
        status = InvoiceStatus.MATCHED_PARTIAL
        reason = None
    else:
        status = InvoiceStatus.MATCHED
        reason = None

    return MatchResult(status=status, variance_pct=max_abs_variance, reason=reason, lines=results)
