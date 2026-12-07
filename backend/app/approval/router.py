"""Approval routes: list my pending steps, decide a step."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.approval.models import ApprovalStep
from app.approval.schemas import DecideResponse, DecisionIn, StepOut
from app.approval.service import decide, pending_steps_for
from app.auth.deps import CurrentUser, require_role
from app.core.db import get_db
from app.core.enums import Role
from app.core.errors import AppError
from app.requisition.models import Requisition

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])

DbSession = Annotated[Session, Depends(get_db)]
ApproverOnly = Annotated[
    object, Depends(require_role(Role.APPROVER.value, Role.PROCUREMENT_MANAGER.value))
]


def _step_out(step: ApprovalStep, req: Requisition) -> StepOut:
    return StepOut(
        id=step.id, requisition_id=req.id, req_no=req.req_no, step_no=step.step_no,
        required_level=step.required_level, decision=step.decision,
        approver_id=step.approver_id, comment=step.comment, subtotal=req.subtotal,
    )


@router.get("", response_model=list[StepOut])
def my_pending(user: CurrentUser, db: DbSession, _: ApproverOnly) -> list[StepOut]:
    """Steps awaiting this approver now (correct level, earlier steps already cleared)."""
    steps = pending_steps_for(db, user.organization_id, user.role, user.approver_level)
    out = []
    for step in steps:
        req = db.get(Requisition, step.requisition_id)
        out.append(_step_out(step, req))
    return out


@router.post("/{step_id}/decide", response_model=DecideResponse)
def decide_step(
    step_id: int, body: DecisionIn, user: CurrentUser, db: DbSession, _: ApproverOnly
) -> DecideResponse:
    """Approve / reject / send back a step (rejection needs a reason; not your own req)."""
    step = db.get(ApprovalStep, step_id)
    if step is None:
        raise AppError("not_found", "Approval step not found", status_code=404)
    req = db.get(Requisition, step.requisition_id)
    if req is None or req.organization_id != user.organization_id:
        raise AppError("not_found", "Approval step not found", status_code=404)

    po = decide(
        db, step, req, user_id=user.user_id, user_role=user.role,
        user_level=user.approver_level, decision=body.decision, comment=body.comment,
    )
    db.commit()
    return DecideResponse(
        step=_step_out(step, req),
        requisition_status=req.status,
        po_no=po.po_no if po else None,
        message=f"Decision recorded: {body.decision}.",
    )
