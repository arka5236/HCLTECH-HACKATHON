"""Requisition routes: create (draft), submit, list, get."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, require_role
from app.core.db import get_db
from app.core.enums import Role
from app.core.errors import AppError
from app.core.pagination import Page, PageParamsDep, paginate
from app.requisition.models import Requisition
from app.requisition.schemas import (
    BudgetOut,
    RequisitionCreate,
    RequisitionOut,
    SubmitResponse,
)
from app.requisition.service import build_requisition, submit_requisition

router = APIRouter(prefix="/api/v1/requisitions", tags=["requisitions"])

DbSession = Annotated[Session, Depends(get_db)]
BuyerOnly = Annotated[object, Depends(require_role(Role.BUYER.value, Role.ADMIN.value))]


def _load_scoped(db: Session, req_id: int, org_id: int) -> Requisition:
    req = db.get(Requisition, req_id)
    if req is None or req.organization_id != org_id:
        raise AppError("not_found", "Requisition not found", status_code=404)
    return req


@router.post("", response_model=RequisitionOut, status_code=201)
def create_requisition(
    body: RequisitionCreate, user: CurrentUser, db: DbSession, _: BuyerOnly
) -> RequisitionOut:
    """Create a priced DRAFT requisition (server computes every price and total)."""
    req = build_requisition(db, user.organization_id, user.user_id, body, date.today())
    db.commit()
    return RequisitionOut.model_validate(req, from_attributes=True)


@router.post("/{req_id}/submit", response_model=SubmitResponse)
def submit(req_id: int, user: CurrentUser, db: DbSession, _: BuyerOnly) -> SubmitResponse:
    """Submit for budget check + approval routing; auto-issues the PO when auto-approved."""
    req = _load_scoped(db, req_id, user.organization_id)
    if req.requester_id != user.user_id and user.role != Role.ADMIN.value:
        raise AppError("forbidden", "You can only submit your own requisition", status_code=403)

    route, budget, po = submit_requisition(db, req, str(user.user_id))
    db.commit()

    if route.auto_approved:
        msg = f"Auto-approved and ordered as {po.po_no} (on-contract, within budget)."
    else:
        chain = " → ".join(route.approver_levels)
        msg = f"Submitted. Approval route: {chain}."
    return SubmitResponse(
        requisition=RequisitionOut.model_validate(req, from_attributes=True),
        auto_approved=route.auto_approved,
        approver_levels=route.approver_levels,
        po_no=po.po_no if po else None,
        budget=BudgetOut(
            within_budget=budget.within_budget,
            remaining_before=budget.remaining_before,
            remaining_after=budget.remaining_after,
            shortfall=budget.shortfall,
        ),
        message=msg,
    )


@router.get("", response_model=Page[RequisitionOut])
def list_requisitions(
    user: CurrentUser, db: DbSession, params: PageParamsDep
) -> Page[RequisitionOut]:
    """List the caller's organization's requisitions (newest first), paginated."""
    stmt = (
        select(Requisition)
        .where(Requisition.organization_id == user.organization_id)
        .order_by(Requisition.id.desc())
    )
    rows, total, total_pages = paginate(db, stmt, params)
    return Page[RequisitionOut](
        items=[RequisitionOut.model_validate(r, from_attributes=True) for r in rows],
        page=params.page, page_size=params.page_size, total=total, total_pages=total_pages,
    )


@router.get("/{req_id}", response_model=RequisitionOut)
def get_requisition(req_id: int, user: CurrentUser, db: DbSession) -> RequisitionOut:
    req = _load_scoped(db, req_id, user.organization_id)
    return RequisitionOut.model_validate(req, from_attributes=True)
