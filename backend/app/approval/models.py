"""ApprovalRule (the matrix, as versioned configuration) and ApprovalStep (decisions).

The matrix is data: each rule row covers a value band and lists the ordered approver
levels required (empty = auto-approve). Off-contract adds a manager (flag on rule). New
ApprovalStep rows (history is never overwritten).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import ApprovalDecision


class ApprovalRule(Base, TimestampMixin):
    __tablename__ = "approval_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(20), index=True)  # e.g. "2026.2"
    min_value: Mapped[Decimal] = money_column()
    max_value: Mapped[Decimal | None] = money_column(nullable=True)  # NULL = no upper bound
    # Ordered approver levels, e.g. "DEPT_HEAD,FINANCE_CONTROLLER". Empty = auto-approve.
    approver_levels: Mapped[str] = mapped_column(String(120), default="")
    off_contract_needs_manager: Mapped[bool] = mapped_column(default=True)
    active: Mapped[bool] = mapped_column(default=True)


class ApprovalStep(Base, TimestampMixin):
    __tablename__ = "approval_step"

    id: Mapped[int] = mapped_column(primary_key=True)
    requisition_id: Mapped[int] = mapped_column(ForeignKey("requisition.id"), index=True)
    step_no: Mapped[int] = mapped_column()
    # Required approver identity: an ApproverLevel value, or PROCUREMENT_MANAGER for off-contract.
    required_level: Mapped[str] = mapped_column(String(30))
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True)
    decision: Mapped[str] = mapped_column(String(20), default=ApprovalDecision.PENDING)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_approvalstep_req_step", "requisition_id", "step_no"),)
