"""Cost-centre budget check.

A requisition's **ex-GST** value is checked against the cost centre's remaining budget
(``annual_budget - spent``). The check is a plain comparison in code — the LLM never decides
whether something is within budget. Phase 4 performs this under a ``SELECT ... FOR UPDATE`` row
lock so two concurrent requisitions cannot both pass against the same remaining amount.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.rules.money import to_money


@dataclass(frozen=True)
class BudgetResult:
    """Outcome of a budget check. ``shortfall`` is 0 when within budget."""

    within_budget: bool
    value_ex_gst: Decimal
    remaining_before: Decimal
    remaining_after: Decimal
    shortfall: Decimal


def budget_check(value_ex_gst: Decimal, remaining: Decimal) -> BudgetResult:
    """Return whether ``value_ex_gst`` fits within ``remaining`` budget.

    Within budget means ``value_ex_gst <= remaining`` (equality passes). ``remaining_after`` is
    what the budget would be if committed; ``shortfall`` is the amount over budget (0 if within).
    """
    value_ex_gst = to_money(value_ex_gst)
    remaining = to_money(remaining)
    within = value_ex_gst <= remaining
    return BudgetResult(
        within_budget=within,
        value_ex_gst=value_ex_gst,
        remaining_before=remaining,
        remaining_after=to_money(remaining - value_ex_gst),
        shortfall=to_money(Decimal("0") if within else value_ex_gst - remaining),
    )
