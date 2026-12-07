"""Purchase-order issue — the one place budget is committed to the ledger.

Called when a requisition is approved (auto or final step). It is **idempotent**: one PO per
requisition (also guarded by a unique constraint), so a retry never creates a second PO. Budget is
committed here under a ``SELECT ... FOR UPDATE`` row lock on the cost centre, so two concurrent
approvals cannot both spend the same remaining budget. Writes a ``PO_ISSUED`` audit row in the
same transaction.
"""

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalogue.models import Supplier
from app.contract.models import Contract
from app.core.enums import ContractStatus, PurchaseOrderStatus, RequisitionStatus
from app.core.errors import AppError
from app.core.ids import next_po_no
from app.organization.models import CostCenter, Organization
from app.purchase_order.models import PurchaseOrder, PurchaseOrderLine
from app.requisition.models import Requisition
from app.rules.budget import budget_check


def issue_po_for_requisition(
    db: Session, req: Requisition, actor_id: str, request_id: str | None = None
) -> PurchaseOrder:
    """Commit budget under a row lock and create the PO. Idempotent per requisition."""
    from app.audit.record import record  # local import avoids a cycle at module load

    existing = db.scalar(
        select(PurchaseOrder).where(PurchaseOrder.requisition_id == req.id)
    )
    if existing is not None:
        return existing  # already issued — idempotent

    # Lock the cost centre so the budget commit is race-free, then re-check against live spent.
    cc = db.execute(
        select(CostCenter).where(CostCenter.id == req.cost_center_id).with_for_update()
    ).scalar_one()
    check = budget_check(req.subtotal, cc.annual_budget - cc.spent)
    if not check.within_budget:
        raise AppError(
            "budget_exceeded",
            f"Requisition {req.req_no} (₹{req.subtotal}) exceeds remaining budget "
            f"₹{check.remaining_before} by ₹{check.shortfall}",
            status_code=409,
        )
    cc.spent = cc.spent + req.subtotal

    contract = db.scalar(
        select(Contract).where(
            Contract.organization_id == req.organization_id,
            Contract.status == ContractStatus.ACTIVE,
        )
    )
    if contract is not None:
        supplier_id = contract.supplier_id
        terms = contract.payment_terms
    else:
        supplier_id = db.scalar(select(Supplier.id).order_by(Supplier.id))
        terms = "Net 30"

    org = db.get(Organization, req.organization_id)
    po = PurchaseOrder(
        po_no=next_po_no(db, org.org_code, date.today().year % 100),
        organization_id=req.organization_id,
        requisition_id=req.id,
        supplier_id=supplier_id,
        status=PurchaseOrderStatus.ISSUED,
        issued_at=datetime.now(UTC),
        payment_terms=terms,
    )
    db.add(po)
    db.flush()
    for rl in req.lines:
        db.add(PurchaseOrderLine(
            purchase_order_id=po.id, sku=rl.sku, qty_ordered=rl.quantity, unit_price=rl.unit_price
        ))

    req.status = RequisitionStatus.ORDERED
    record(
        db, actor_id=actor_id, action="PO_ISSUED", entity="purchase_order", entity_id=str(po.id),
        organization_id=req.organization_id, request_id=request_id,
        after={"poNo": po.po_no, "reqNo": req.req_no, "subtotal": str(req.subtotal),
               "supplierId": supplier_id},
    )
    return po
