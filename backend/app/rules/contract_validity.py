"""Contract validity and expiry warning.

A contract price may only be used on a date within ``[valid_from, valid_to]``. Outside that
window the SKU is treated as off-contract (→ Procurement manager). Within 30 days of expiry the
price is still usable but flagged so the UI can warn the buyer. ``today`` is always passed in, so
the rule stays pure and testable.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

WARN_WINDOW_DAYS = 30


class ValidityState(StrEnum):
    NOT_YET_VALID = "NOT_YET_VALID"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class ValidityResult:
    """Validity outcome. ``usable`` is true only when ACTIVE; ``expiring_soon`` warns of expiry."""

    state: ValidityState
    usable: bool
    expiring_soon: bool
    days_to_expiry: int


def contract_validity(
    valid_from: date,
    valid_to: date,
    today: date,
    warn_days: int = WARN_WINDOW_DAYS,
) -> ValidityResult:
    """Classify a contract on ``today`` and flag imminent expiry.

    ``days_to_expiry`` is negative once expired. ``expiring_soon`` is true only while still
    active and within ``warn_days`` of ``valid_to``.
    """
    days_to_expiry = (valid_to - today).days

    if today < valid_from:
        state = ValidityState.NOT_YET_VALID
    elif today > valid_to:
        state = ValidityState.EXPIRED
    else:
        state = ValidityState.ACTIVE

    usable = state is ValidityState.ACTIVE
    expiring_soon = usable and 0 <= days_to_expiry <= warn_days
    return ValidityResult(
        state=state,
        usable=usable,
        expiring_soon=expiring_soon,
        days_to_expiry=days_to_expiry,
    )
