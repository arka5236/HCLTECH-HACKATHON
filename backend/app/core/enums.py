"""Shared domain enums.

Stored in the database as plain strings (not native PG enums) to keep migrations simple. Code uses
these ``StrEnum`` classes for validation and readability.
"""

from enum import StrEnum


class Role(StrEnum):
    BUYER = "BUYER"
    APPROVER = "APPROVER"
    FINANCE = "FINANCE"
    PROCUREMENT_MANAGER = "PROCUREMENT_MANAGER"
    ADMIN = "ADMIN"


class ApproverLevel(StrEnum):
    """A sub-type of the APPROVER role used by the approval matrix routing."""

    DEPT_HEAD = "DEPT_HEAD"
    FINANCE_CONTROLLER = "FINANCE_CONTROLLER"
    CFO = "CFO"


class OrgStatus(StrEnum):
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    ACTIVE = "ACTIVE"


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class ContractStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"


class RequisitionStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ORDERED = "ORDERED"


class ApprovalDecision(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SENT_BACK = "SENT_BACK"


class PurchaseOrderStatus(StrEnum):
    ISSUED = "ISSUED"
    PARTLY_RECEIVED = "PARTLY_RECEIVED"
    RECEIVED = "RECEIVED"
    CLOSED = "CLOSED"
    CANCELED = "CANCELED"


class InvoiceStatus(StrEnum):
    MATCHED = "MATCHED"
    MATCHED_PARTIAL = "MATCHED_PARTIAL"
    ON_HOLD = "ON_HOLD"
    PAID = "PAID"


class DocumentStatus(StrEnum):
    APPROVED = "APPROVED"
    SUPERSEDED = "SUPERSEDED"


class AiModule(StrEnum):
    AI_A = "AI_A"
    AI_B = "AI_B"
