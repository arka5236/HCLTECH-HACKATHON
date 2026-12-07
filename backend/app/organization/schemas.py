"""Registration request/response models."""

from pydantic import EmailStr, Field

from app.core.schemas import CamelModel, Money


class RegisterRequest(CamelModel):
    legal_name: str = Field(min_length=2, max_length=200)
    gstin: str = Field(min_length=15, max_length=15)
    pan: str = Field(min_length=10, max_length=10)
    company_type: str | None = None
    state: str | None = None
    address: str | None = None
    # First user — becomes the company ADMIN.
    admin_name: str = Field(min_length=2, max_length=120)
    admin_email: EmailStr
    admin_password: str = Field(min_length=8, max_length=128)
    admin_mobile: str | None = None


class OrgOut(CamelModel):
    id: int
    org_code: str
    legal_name: str
    gstin: str
    pan: str
    status: str
    payment_terms: str
    credit_limit: Money | None = None


class RegisterResponse(CamelModel):
    organization: OrgOut
    admin_user_id: int
    message: str
