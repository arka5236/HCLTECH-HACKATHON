"""Requisition request/response models."""

from datetime import date

from pydantic import Field

from app.core.schemas import CamelModel, Money


class RequisitionLineIn(CamelModel):
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1)


class RequisitionCreate(CamelModel):
    cost_center_id: int
    lines: list[RequisitionLineIn] = Field(min_length=1)
    delivery_location: str | None = None
    required_by: date | None = None
    justification: str | None = None


class RequisitionLineOut(CamelModel):
    sku: str
    quantity: int
    unit_price: Money
    line_total: Money


class RequisitionOut(CamelModel):
    id: int
    req_no: str
    status: str
    cost_center_id: int
    subtotal: Money
    gst: Money
    total: Money
    has_off_contract: bool
    lines: list[RequisitionLineOut] = []


class BudgetOut(CamelModel):
    within_budget: bool
    remaining_before: Money
    remaining_after: Money
    shortfall: Money


class SubmitResponse(CamelModel):
    requisition: RequisitionOut
    auto_approved: bool
    approver_levels: list[str]
    po_no: str | None = None
    budget: BudgetOut
    message: str
