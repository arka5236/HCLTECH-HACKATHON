"""Approval decisions — sequential, authority-checked, audited.

Enforced in code: an approver can act only at their own level (or Procurement manager for the
off-contract step); steps are taken in order (an earlier pending step blocks a later one); a
rejection must carry a reason; and nobody can approve their own requisition. When the final step
is approved, the requisition is approved and its PO issued in the same transaction.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.approval.models import ApprovalStep
from app.core.enums import ApprovalDecision, RequisitionStatus, Role
from app.core.errors import AppError
from app.purchase_order.service import issue_po_for_requisition
from app.requisition.models import Requisition


def _authorized(user_role: str, user_level: str | None, required_level: str) -> bool:
    if required_level == Role.PROCUREMENT_MANAGER.value:
        return user_role == Role.PROCUREMENT_MANAGER.value
    return user_role == Role.APPROVER.value and user_level == required_level


def pending_steps_for(db: Session, org_id: int, role: str, level: str | None) -> list[ApprovalStep]:
    """Current (actionable) pending steps for this approver in their organization."""
    rows = db.execute(
        select(ApprovalStep, Requisition)
        .join(Requisition, ApprovalStep.requisition_id == Requisition.id)
        .where(
            Requisition.organization_id == org_id,
            ApprovalStep.decision == ApprovalDecision.PENDING,
        )
        .order_by(ApprovalStep.requisition_id, ApprovalStep.step_no)
    ).all()

    actionable: list[ApprovalStep] = []
    seen_blocked: set[int] = set()
    for step, _req in rows:
        # Skip a step if an earlier step on the same requisition is still pending.
        earlier_pending = db.scalar(
            select(ApprovalStep.id).where(
                ApprovalStep.requisition_id == step.requisition_id,
                ApprovalStep.step_no < step.step_no,
                ApprovalStep.decision == ApprovalDecision.PENDING,
            )
        )
        if earlier_pending is not None:
            seen_blocked.add(step.requisition_id)
            continue
        if _authorized(role, level, step.required_level):
            actionable.append(step)
    return actionable


def decide(
    db: Session,
    step: ApprovalStep,
    req: Requisition,
    *,
    user_id: int,
    user_role: str,
    user_level: str | None,
    decision: ApprovalDecision,
    comment: str | None,
    request_id: str | None = None,
):
    """Apply a decision to a step. Returns ``(purchase_order_or_None,)``-style PO or None."""
    from app.audit.record import record

    if not _authorized(user_role, user_level, step.required_level):
        raise AppError("forbidden", f"This step requires {step.required_level}", status_code=403)
    if req.requester_id == user_id:
        raise AppError("forbidden", "You cannot approve your own requisition", status_code=403)
    if step.decision != ApprovalDecision.PENDING:
        raise AppError("invalid_state", "This step has already been decided", status_code=409)

    earlier_pending = db.scalar(
        select(ApprovalStep.id).where(
            ApprovalStep.requisition_id == req.id,
            ApprovalStep.step_no < step.step_no,
            ApprovalStep.decision == ApprovalDecision.PENDING,
        )
    )
    if earlier_pending is not None:
        raise AppError("out_of_order", "An earlier approval step is still pending", status_code=409)

    needs_reason = decision in (ApprovalDecision.REJECTED, ApprovalDecision.SENT_BACK)
    if needs_reason and not (comment or "").strip():
        raise AppError("comment_required", "A reason is required to reject or send back",
                       status_code=422)

    before = {"decision": step.decision}
    step.decision = decision
    step.approver_id = user_id
    step.comment = comment
    step.decided_at = datetime.now(UTC)

    po = None
    if decision == ApprovalDecision.REJECTED:
        req.status = RequisitionStatus.REJECTED
    elif decision == ApprovalDecision.SENT_BACK:
        req.status = RequisitionStatus.DRAFT
    else:  # APPROVED
        last_step_no = db.scalar(
            select(ApprovalStep.step_no)
            .where(ApprovalStep.requisition_id == req.id)
            .order_by(ApprovalStep.step_no.desc())
        )
        if step.step_no == last_step_no:
            req.status = RequisitionStatus.APPROVED
            po = issue_po_for_requisition(db, req, str(user_id), request_id)

    record(
        db, actor_id=str(user_id), action="APPROVAL_DECIDED", entity="approval_step",
        entity_id=str(step.id), organization_id=req.organization_id, request_id=request_id,
        before=before,
        after={"reqNo": req.req_no, "stepNo": step.step_no, "requiredLevel": step.required_level,
               "decision": str(decision), "comment": comment},
    )
    db.flush()
    return po
