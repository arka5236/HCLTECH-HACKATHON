"""Approval routing (matrix v2026.2).

The matrix is *configuration*, not hard-coded logic: each band is a value range plus the ordered
approver levels it requires (empty = auto-approve). This function walks the bands for an ex-GST
amount and returns the sequence of approvers. Any off-contract line adds the Procurement manager
to the end, whatever the value — so even a tiny off-contract order is never auto-approved.

Values are ex-GST. Band edges are paise-precise (e.g. 50000.01) so a value lands in exactly one
band. The LLM has no part in this; approval authority is pure code.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.enums import Role
from app.rules.money import to_money

PROCUREMENT_MANAGER = Role.PROCUREMENT_MANAGER.value


@dataclass(frozen=True)
class RuleBand:
    """One row of the approval matrix.

    ``max_value=None`` means no upper bound. ``approver_levels`` is the ordered list of required
    approver levels for the band (empty list = auto-approve when fully on-contract and in budget).
    """

    min_value: Decimal
    max_value: Decimal | None
    approver_levels: list[str]
    off_contract_needs_manager: bool = True

    @classmethod
    def from_rule(cls, rule: object) -> "RuleBand":
        """Build a band from an ORM ``ApprovalRule`` (or any object with the same attributes).

        ``approver_levels`` on the row is a comma-separated string; it is split here so the rules
        engine stays free of storage concerns.
        """
        raw = getattr(rule, "approver_levels", "") or ""
        levels = [part.strip() for part in raw.split(",") if part.strip()]
        return cls(
            min_value=Decimal(str(rule.min_value)),
            max_value=None if rule.max_value is None else Decimal(str(rule.max_value)),
            approver_levels=levels,
            off_contract_needs_manager=bool(rule.off_contract_needs_manager),
        )


@dataclass(frozen=True)
class RouteResult:
    """The resolved approval chain. ``auto_approved`` is true only when no approver is needed."""

    approver_levels: list[str]
    auto_approved: bool
    band: RuleBand


class NoBandError(Exception):
    """Raised when no band in the matrix covers the amount (misconfigured matrix)."""


def approval_route(
    amount_ex_gst: Decimal,
    has_off_contract: bool,
    bands: list[RuleBand],
) -> RouteResult:
    """Resolve the ordered approver chain for an ex-GST amount.

    Picks the single band where ``min_value <= amount <= max_value`` (``max_value=None`` is
    unbounded), takes its approver levels, and appends the Procurement manager when the order has
    any off-contract line and the band requires it. ``auto_approved`` is true only if the final
    chain is empty.
    """
    amount = to_money(amount_ex_gst)

    band = next(
        (
            b
            for b in bands
            if b.min_value <= amount and (b.max_value is None or amount <= b.max_value)
        ),
        None,
    )
    if band is None:
        raise NoBandError(f"no approval band covers amount={amount}")

    levels = list(band.approver_levels)
    if has_off_contract and band.off_contract_needs_manager:
        if PROCUREMENT_MANAGER not in levels:
            levels.append(PROCUREMENT_MANAGER)

    return RouteResult(approver_levels=levels, auto_approved=not levels, band=band)
