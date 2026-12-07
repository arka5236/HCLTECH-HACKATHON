"""Phase 2 — business-rules engine tests.

Every assertion is pinned to an exact number, ID or route from the brief / acceptance checklist.
These run fully offline (no DB, no AI). If any brief number changes, a test here must change too.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core.enums import ApproverLevel, InvoiceStatus, Role
from app.rules.approval_route import RuleBand, approval_route
from app.rules.budget import budget_check
from app.rules.contract_validity import ValidityState, contract_validity
from app.rules.gst import OrderLine, price_order
from app.rules.three_way_match import MatchLine, three_way_match
from app.rules.tier_pricing import OffContractError, Tier, unit_price


def D(x: str) -> Decimal:  # noqa: N802 - tiny money-literal helper
    return Decimal(x)


# ---- Canonical Meridian contract tiers (brief §9) --------------------------------------------

VL14 = [Tier(1, D("54900")), Tier(10, D("52700")), Tier(50, D("50500"))]
CV24 = [Tier(1, D("9400")), Tier(10, D("8900")), Tier(50, D("8500"))]
DKC1 = [Tier(1, D("7900")), Tier(10, D("7500")), Tier(50, D("7200"))]
ELT2 = [Tier(1, D("6600")), Tier(10, D("6200")), Tier(50, D("5900"))]
PPA4 = [Tier(1, D("1120")), Tier(50, D("1050"))]
HS200 = [Tier(1, D("3450"))]


# ---- Approval matrix v2026.2 (brief §4), paise-precise band edges ----------------------------

MATRIX = [
    RuleBand(D("0"), D("50000"), []),
    RuleBand(D("50000.01"), D("500000"), [ApproverLevel.DEPT_HEAD.value]),
    RuleBand(
        D("500000.01"),
        D("2500000"),
        [ApproverLevel.DEPT_HEAD.value, ApproverLevel.FINANCE_CONTROLLER.value],
    ),
    RuleBand(
        D("2500000.01"),
        None,
        [
            ApproverLevel.DEPT_HEAD.value,
            ApproverLevel.FINANCE_CONTROLLER.value,
            ApproverLevel.CFO.value,
        ],
    ),
]


# ============================== tier pricing =================================================


@pytest.mark.parametrize(
    "qty,expected",
    [(1, "54900"), (5, "54900"), (9, "54900"), (10, "52700"), (20, "52700"),
     (40, "52700"), (49, "52700"), (50, "50500"), (200, "50500")],
)
def test_vl14_tier_boundaries(qty, expected):
    assert unit_price(VL14, qty) == D(expected)


def test_paper_two_tiers():
    assert unit_price(PPA4, 49) == D("1120")
    assert unit_price(PPA4, 50) == D("1050")


def test_flat_price_headset():
    assert unit_price(HS200, 1) == D("3450")
    assert unit_price(HS200, 500) == D("3450")


def test_off_contract_sku_rejected():
    # No tiers = SKU not on the company's contract list → cannot be priced.
    with pytest.raises(OffContractError):
        unit_price([], 10)


def test_non_positive_qty_rejected():
    with pytest.raises(ValueError):
        unit_price(VL14, 0)


# ============================== GST & order totals ===========================================


def test_req_2026_0457_totals():
    """20 each of laptop/monitor/dock/chair → ₹15,06,000 + 18% GST = ₹17,77,080 (brief §9)."""
    order = price_order(
        [
            OrderLine("VL-14", VL14, 20),
            OrderLine("CV-24", CV24, 20),
            OrderLine("DK-C1", DKC1, 20),
            OrderLine("EL-T2", ELT2, 20),
        ]
    )
    assert [line.unit_price for line in order.lines] == [
        D("52700"), D("8900"), D("7500"), D("6200"),
    ]
    assert order.subtotal == D("1506000.00")
    assert order.gst == D("271080.00")
    assert order.total == D("1777080.00")


def test_laptops_to_50_drops_tier():
    """Acceptance §5: change laptops to 50 → unit price drops to 50,500."""
    order = price_order([OrderLine("VL-14", VL14, 50)])
    assert order.lines[0].unit_price == D("50500")
    assert order.subtotal == D("2525000.00")


# ============================== budget check =================================================


def test_req_within_budget_leaves_344000():
    """Acceptance §6: ₹15,06,000 on CC-PUN-IT (remaining ₹18,50,000) → ₹3,44,000 left."""
    result = budget_check(D("1506000"), D("1850000"))
    assert result.within_budget is True
    assert result.remaining_after == D("344000.00")
    assert result.shortfall == D("0.00")


def test_40_laptops_blocked():
    """Acceptance §7: 40 laptops (₹21,08,000) exceed ₹18,50,000 → blocked."""
    value = unit_price(VL14, 40) * 40  # 52,700 * 40
    assert value == D("2108000")
    result = budget_check(value, D("1850000"))
    assert result.within_budget is False
    assert result.shortfall == D("258000.00")


def test_budget_equality_passes():
    result = budget_check(D("1850000"), D("1850000"))
    assert result.within_budget is True
    assert result.remaining_after == D("0.00")


# ============================== approval route ===============================================


def test_15_lakh_route_dept_then_finance():
    """Acceptance §6/§16: ₹15,06,000 → Dept head then Finance controller."""
    route = approval_route(D("1506000"), has_off_contract=False, bands=MATRIX)
    assert route.approver_levels == [
        ApproverLevel.DEPT_HEAD.value,
        ApproverLevel.FINANCE_CONTROLLER.value,
    ]
    assert route.auto_approved is False


def test_4_chairs_auto_approved():
    """Acceptance §10: 4 ErgoLite chairs (₹26,400), on-contract + in budget → auto-approved."""
    value = unit_price(ELT2, 4) * 4  # 6,600 * 4
    assert value == D("26400")
    route = approval_route(value, has_off_contract=False, bands=MATRIX)
    assert route.approver_levels == []
    assert route.auto_approved is True


def test_off_contract_small_order_needs_manager():
    """Any off-contract line adds Procurement manager, even below ₹50k (no longer auto)."""
    route = approval_route(D("26400"), has_off_contract=True, bands=MATRIX)
    assert route.approver_levels == [Role.PROCUREMENT_MANAGER.value]
    assert route.auto_approved is False


def test_off_contract_appends_manager_to_chain():
    route = approval_route(D("1506000"), has_off_contract=True, bands=MATRIX)
    assert route.approver_levels == [
        ApproverLevel.DEPT_HEAD.value,
        ApproverLevel.FINANCE_CONTROLLER.value,
        Role.PROCUREMENT_MANAGER.value,
    ]


def test_above_25_lakh_adds_cfo():
    route = approval_route(D("3000000"), has_off_contract=False, bands=MATRIX)
    assert route.approver_levels == [
        ApproverLevel.DEPT_HEAD.value,
        ApproverLevel.FINANCE_CONTROLLER.value,
        ApproverLevel.CFO.value,
    ]


@pytest.mark.parametrize(
    "amount,expected_len",
    [("50000", 0), ("50000.01", 1), ("500000", 1), ("500000.01", 2),
     ("2500000", 2), ("2500000.01", 3)],
)
def test_band_boundaries(amount, expected_len):
    route = approval_route(D(amount), has_off_contract=False, bands=MATRIX)
    assert len(route.approver_levels) == expected_len


def test_rule_band_from_orm_like_row():
    """RuleBand.from_rule splits the stored comma-string of levels."""

    class Row:
        min_value = D("500000.01")
        max_value = D("2500000")
        approver_levels = "DEPT_HEAD,FINANCE_CONTROLLER"
        off_contract_needs_manager = True

    band = RuleBand.from_rule(Row())
    assert band.approver_levels == ["DEPT_HEAD", "FINANCE_CONTROLLER"]
    assert band.max_value == D("2500000")


# ============================== three-way match ==============================================


def test_inv_7742_on_hold_dock_variance():
    """Acceptance §12: INV-26-7742 dock billed ₹7,650 vs PO ₹7,500 = +2.0% → ON_HOLD."""
    result = three_way_match(
        [MatchLine("DK-C1", D("7500"), D("7650"), ordered_qty=20, received_qty=20, invoiced_qty=20)]
    )
    assert result.status is InvoiceStatus.ON_HOLD
    assert result.variance_pct == D("2.000")
    assert result.reason is not None and "DK-C1" in result.reason


def test_inv_7731_matched():
    """Acceptance §12: all prices equal, fully received → MATCHED (releasable)."""
    result = three_way_match(
        [
            MatchLine("VL-14", D("52700"), D("52700"), 20, 20, 20),
            MatchLine("CV-24", D("8900"), D("8900"), 20, 20, 20),
        ]
    )
    assert result.status is InvoiceStatus.MATCHED
    assert result.variance_pct == D("0.000")
    assert result.reason is None


def test_inv_7758_matched_partial():
    """Acceptance §12: prices fine but only 12 of 20 chairs received → MATCHED_PARTIAL."""
    result = three_way_match(
        [MatchLine("EL-T2", D("6200"), D("6200"), ordered_qty=20, received_qty=12, invoiced_qty=12)]
    )
    assert result.status is InvoiceStatus.MATCHED_PARTIAL
    assert result.reason is None


def test_over_invoiced_goes_on_hold():
    result = three_way_match(
        [MatchLine("EL-T2", D("6200"), D("6200"), ordered_qty=20, received_qty=12, invoiced_qty=15)]
    )
    assert result.status is InvoiceStatus.ON_HOLD


def test_price_tolerance_edge():
    """Exactly 1% is within tolerance; just over 1% holds."""
    at_limit = three_way_match([MatchLine("DK-C1", D("7500"), D("7575"), 10, 10, 10)])
    assert at_limit.status is InvoiceStatus.MATCHED
    over = three_way_match([MatchLine("DK-C1", D("7500"), D("7576"), 10, 10, 10)])
    assert over.status is InvoiceStatus.ON_HOLD


# ============================== contract validity ============================================


def test_contract_active_mid_window():
    r = contract_validity(date(2026, 1, 1), date(2026, 12, 31), today=date(2026, 6, 1))
    assert r.state is ValidityState.ACTIVE
    assert r.usable is True
    assert r.expiring_soon is False


def test_contract_expired():
    r = contract_validity(date(2025, 1, 1), date(2025, 12, 31), today=date(2026, 6, 1))
    assert r.state is ValidityState.EXPIRED
    assert r.usable is False


def test_contract_not_yet_valid():
    r = contract_validity(date(2027, 1, 1), date(2027, 12, 31), today=date(2026, 6, 1))
    assert r.state is ValidityState.NOT_YET_VALID
    assert r.usable is False


def test_contract_expiring_soon_flag():
    r = contract_validity(date(2026, 1, 1), date(2026, 12, 31), today=date(2026, 12, 10))
    assert r.state is ValidityState.ACTIVE
    assert r.usable is True
    assert r.expiring_soon is True
    assert r.days_to_expiry == 21
