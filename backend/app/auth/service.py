"""Authentication service — credential check against the database.

This is the only place in the request lifecycle that reads the user table for auth: everything
afterward is stateless JWT. A failed login returns ``None`` (the router maps that to a generic
401 that does not reveal whether the email exists).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import AppUser
from app.core.enums import UserStatus
from app.core.security import verify_password


def authenticate(db: Session, email: str, password: str) -> AppUser | None:
    """Return the active user if email + password match, else ``None``."""
    user = db.scalar(select(AppUser).where(AppUser.email == email))
    if user is None:
        return None
    if user.status != UserStatus.ACTIVE:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user
