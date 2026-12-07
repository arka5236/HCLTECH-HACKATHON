"""Auth routes: login and current-user."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser
from app.auth.schemas import LoginRequest, TokenResponse, UserOut
from app.auth.service import authenticate
from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import create_access_token

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    """Verify credentials and issue a JWT. Generic 401 on any failure (no user enumeration)."""
    user = authenticate(db, str(body.email), body.password)
    if user is None:
        raise AppError("invalid_credentials", "Incorrect email or password", status_code=401)

    token = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        role=user.role,
        approver_level=user.approver_level,
        email=user.email,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.jwt_expiry_minutes * 60,
        user=UserOut(
            id=user.id,
            name=user.name,
            email=user.email,
            role=user.role,
            approver_level=user.approver_level,
            organization_id=user.organization_id,
        ),
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    """Return the identity encoded in the caller's token (stateless — no DB read)."""
    return UserOut(
        id=user.user_id,
        name=user.email or f"user-{user.user_id}",
        email=user.email or "",
        role=user.role,
        approver_level=user.approver_level,
        organization_id=user.organization_id,
    )
