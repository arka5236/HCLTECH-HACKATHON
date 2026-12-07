"""Public registration route."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.audit.record import record
from app.core.db import get_db
from app.organization.schemas import OrgOut, RegisterRequest, RegisterResponse
from app.organization.service import register_company

router = APIRouter(prefix="/api/v1", tags=["registration"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: DbSession) -> RegisterResponse:
    """Register a company (Pending verification) and create its first ADMIN user."""
    org, admin = register_company(db, body)
    record(
        db,
        actor_id=str(admin.id),
        action="COMPANY_REGISTERED",
        entity="organization",
        entity_id=str(org.id),
        organization_id=org.id,
        after={"orgCode": org.org_code, "gstin": org.gstin, "pan": org.pan,
               "adminEmail": admin.email},
    )
    db.commit()
    return RegisterResponse(
        organization=OrgOut.model_validate(org, from_attributes=True),
        admin_user_id=admin.id,
        message="Company registered. Status: Pending verification. The admin user can sign in.",
    )
