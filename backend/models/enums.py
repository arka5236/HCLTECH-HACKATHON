from enum import StrEnum


class OrgStatus(StrEnum):
    PENDING_VERIFICATION = "Pending verification"
    ACTIVE = "Active"


class UserRole(StrEnum):
    BUYER = "Buyer"
    APPROVER = "Approver"
    FINANCE = "Finance"
    MANAGER = "Manager"
    ADMIN = "Admin"


class UserStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class CatalogStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class RequisitionStatus(StrEnum):
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    CHANGES_REQUESTED = "Changes requested"
    ORDERED = "Ordered"


class ApprovalDecision(StrEnum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    CHANGES_REQUESTED = "Changes requested"


class POStatus(StrEnum):
    ISSUED = "Issued"
    PARTLY_RECEIVED = "Partly received"
    RECEIVED = "Received"
    CLOSED = "Closed"
    CANCELED = "Canceled"


class InvoiceStatus(StrEnum):
    MATCHED = "Matched"
    MATCHED_PARTIAL = "Matched, partial"
    ON_HOLD = "On hold"
    PAID = "Paid"


class AiModuleType(StrEnum):
    AI_A = "AI-A"
    AI_B = "AI-B"
    AI_C = "AI-C"


class AgentActionStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    BLOCKED = "blocked"