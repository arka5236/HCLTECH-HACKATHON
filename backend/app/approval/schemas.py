"""Approval request/response models."""

from app.core.enums import ApprovalDecision
from app.core.schemas import CamelModel, Money


class DecisionIn(CamelModel):
    decision: ApprovalDecision
    comment: str | None = None


class StepOut(CamelModel):
    id: int
    requisition_id: int
    req_no: str
    step_no: int
    required_level: str
    decision: str
    approver_id: int | None = None
    comment: str | None = None
    subtotal: Money


class DecideResponse(CamelModel):
    step: StepOut
    requisition_status: str
    po_no: str | None = None
    message: str
