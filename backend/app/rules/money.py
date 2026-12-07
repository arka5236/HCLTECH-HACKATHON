"""Decimal money helpers.

All money is ``decimal.Decimal`` built from strings — never float. Everything in the rules
engine rounds through these helpers so results are reproducible to the paise, independent of
platform float behaviour.
"""

from decimal import ROUND_HALF_UP, Decimal

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")


def to_money(value: Decimal) -> Decimal:
    """Quantize to 2 decimal places (paise) with banker-free half-up rounding."""
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def to_pct(value: Decimal) -> Decimal:
    """Quantize a percentage to 3 decimal places (matches ``invoice.variance_pct``)."""
    return value.quantize(THREE_DP, rounding=ROUND_HALF_UP)
