"""Registration logic: validate GSTIN/PAN, reject duplicates, create org + first admin.

Validation is pure code (never the LLM): GSTIN must match the 15-char government format, the PAN
must equal characters 3–12 of the GSTIN, and the GSTIN must be unique. A new company starts
``PENDING_VERIFICATION``; its first user is created as ``ADMIN`` and can sign in immediately.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import AppUser
from app.core.enums import OrgStatus, Role, UserStatus
from app.core.errors import AppError, FieldError
from app.core.security import hash_password
from app.organization.models import Organization
from app.organization.schemas import RegisterRequest

# 2-digit state code, 5-letter + 4-digit + 1-letter PAN, entity digit, 'Z', 1 check char.
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$")


def pan_from_gstin(gstin: str) -> str:
    """The embedded PAN is characters 3–12 of the GSTIN (0-indexed slice [2:12])."""
    return gstin[2:12]


def _validate(db: Session, body: RegisterRequest) -> None:
    errors: list[FieldError] = []
    gstin = body.gstin.upper()
    pan = body.pan.upper()

    if not GSTIN_RE.match(gstin):
        errors.append(FieldError(field="gstin", message="GSTIN must be a valid 15-character GSTIN"))
    elif pan != pan_from_gstin(gstin):
        errors.append(
            FieldError(field="pan", message="PAN must match characters 3-12 of the GSTIN")
        )

    if errors:
        raise AppError("invalid_registration", "Registration details are invalid",
                       status_code=422, field_errors=errors)

    exists = db.scalar(select(Organization.id).where(Organization.gstin == gstin))
    if exists is not None:
        raise AppError(
            "duplicate_gstin", "A company with this GSTIN is already registered",
            status_code=409,
            field_errors=[FieldError(field="gstin", message="GSTIN already registered")],
        )


def register_company(db: Session, body: RegisterRequest) -> tuple[Organization, AppUser]:
    """Validate and create the organization + its first (ADMIN) user. Caller commits."""
    _validate(db, body)
    gstin = body.gstin.upper()

    org = Organization(
        org_code="PENDING",  # replaced with a stable code after we have the id
        legal_name=body.legal_name,
        company_type=body.company_type,
        gstin=gstin,
        pan=body.pan.upper(),
        state=body.state,
        address=body.address,
        status=OrgStatus.PENDING_VERIFICATION,
        payment_terms="Net 30",
    )
    db.add(org)
    db.flush()
    prefix = re.sub(r"[^A-Z]", "", body.legal_name.upper())[:2] or "OR"
    org.org_code = f"{prefix}-{org.id:05d}"

    admin = AppUser(
        organization_id=org.id,
        name=body.admin_name,
        email=str(body.admin_email).lower(),
        mobile=body.admin_mobile,
        password_hash=hash_password(body.admin_password),
        role=Role.ADMIN,
        status=UserStatus.ACTIVE,
    )
    db.add(admin)
    db.flush()
    return org, admin
