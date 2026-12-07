"""Requisition pricing and submission — all money and routing computed server-side.

Pricing: each line is priced from the caller's contract tier (code, not the client's number). A
line whose SKU is on the master catalogue but not on the company's active contract is priced at
list price and flagged off-contract (→ Procurement manager). A fake SKU (not on the catalogue at
all) is rejected. Submission runs the budget check under a lock and resolves the approval route; a
fully on-contract, in-budget order under ₹50k is auto-approved and its PO issued immediately.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.approval.models import ApprovalRule, ApprovalStep
from app.catalogue.models import Product
from app.contract.models import ContractPrice
from app.core.enums import ApprovalDecision, RequisitionStatus
from app.core.errors import AppError, FieldError
from app.core.ids import next_req_no
from app.organization.models import CostCenter
from app.purchase_order.service import issue_po_for_requisition
from app.requisition.models import Requisition, RequisitionLine
from app.requisition.schemas import RequisitionCreate
from app.rules.approval_route import RuleBand, approval_route
from app.rules.budget import budget_check
from app.rules.gst import gst_amount
from app.rules.money import to_money
from app.rules.tier_pricing import Tier, unit_price


def _org_tiers(db: Session, org_id: int, sku: str, today: date) -> list[Tier]:
    rows = db.scalars(
        select(ContractPrice).where(
            ContractPrice.organization_id == org_id,
            ContractPrice.sku == sku,
            ContractPrice.valid_from <= today,
            ContractPrice.valid_to >= today,
        )
    ).all()
    return [Tier(min_qty=r.min_qty, unit_price=r.unit_price) for r in rows]


def build_requisition(
    db: Session, org_id: int, requester_id: int, body: RequisitionCreate, today: date
) -> Requisition:
    """Price the lines, compute totals, and persist a DRAFT requisition. Caller commits."""
    cc = db.scalar(
        select(CostCenter).where(
            CostCenter.id == body.cost_center_id, CostCenter.organization_id == org_id
        )
    )
    if cc is None:
        raise AppError("invalid_cost_center", "Cost centre not found for your organization",
                       status_code=404)

    req = Requisition(
        req_no=next_req_no(db, today.year),
        organization_id=org_id,
        requester_id=requester_id,
        cost_center_id=cc.id,
        delivery_location=body.delivery_location,
        required_by=body.required_by,
        justification=body.justification,
        status=RequisitionStatus.DRAFT,
    )
    db.add(req)
    db.flush()

    subtotal = Decimal("0")
    has_off_contract = False
    for line in body.lines:
        product = db.scalar(select(Product).where(Product.sku == line.sku))
        if product is None:
            raise AppError(
                "invalid_sku", f"Unknown SKU: {line.sku}", status_code=422,
                field_errors=[
                    FieldError(field="sku", message=f"{line.sku} is not in the catalogue")
                ],
            )
        tiers = _org_tiers(db, org_id, line.sku, today)
        if tiers:
            price = unit_price(tiers, line.quantity)
        else:
            price = product.list_price  # off-contract: list price, needs Procurement manager
            has_off_contract = True

        line_total = to_money(price * line.quantity)
        subtotal += line_total
        db.add(RequisitionLine(
            requisition_id=req.id, sku=line.sku, quantity=line.quantity,
            unit_price=price, line_total=line_total,
        ))

    req.subtotal = to_money(subtotal)
    req.gst = gst_amount(req.subtotal)
    req.total = to_money(req.subtotal + req.gst)
    req.has_off_contract = has_off_contract
    db.flush()
    return req


def _active_bands(db: Session) -> list[RuleBand]:
    rules = db.scalars(
        select(ApprovalRule).where(ApprovalRule.active.is_(True)).order_by(ApprovalRule.min_value)
    ).all()
    return [RuleBand.from_rule(r) for r in rules]


def submit_requisition(
    db: Session, req: Requisition, actor_id: str, request_id: str | None = None
):
    """Budget-check (locked), resolve the route, create steps or auto-issue the PO.

    Returns ``(route_result, budget_result, purchase_order_or_None)``.
    """
    from app.audit.record import record

    if req.status != RequisitionStatus.DRAFT:
        raise AppError("invalid_state", "Only a draft requisition can be submitted",
                       status_code=409)

    cc = db.execute(
        select(CostCenter).where(CostCenter.id == req.cost_center_id).with_for_update()
    ).scalar_one()
    budget = budget_check(req.subtotal, cc.annual_budget - cc.spent)
    if not budget.within_budget:
        raise AppError(
            "budget_exceeded",
            f"Requisition {req.req_no} (₹{req.subtotal}) exceeds remaining budget "
            f"₹{budget.remaining_before} by ₹{budget.shortfall}. Reduce quantities or split it.",
            status_code=409,
        )

    route = approval_route(req.subtotal, req.has_off_contract, _active_bands(db))
    record(
        db, actor_id=actor_id, action="REQUISITION_SUBMITTED", entity="requisition",
        entity_id=str(req.id), organization_id=req.organization_id, request_id=request_id,
        after={"reqNo": req.req_no, "subtotal": str(req.subtotal),
               "approverLevels": route.approver_levels, "autoApproved": route.auto_approved},
    )

    po = None
    if route.auto_approved:
        req.status = RequisitionStatus.APPROVED
        po = issue_po_for_requisition(db, req, actor_id, request_id)
    else:
        req.status = RequisitionStatus.SUBMITTED
        for step_no, level in enumerate(route.approver_levels, start=1):
            db.add(ApprovalStep(
                requisition_id=req.id, step_no=step_no, required_level=level,
                decision=ApprovalDecision.PENDING,
            ))

    db.flush()
    return route, budget, po
