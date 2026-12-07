"""Password hashing and JWT issue/verify.

Authentication is **stateless**: login verifies the password against the database once, then the
signed JWT carries the identity claims (user id, organization, role, approver level) the rest of
the request lifecycle needs. ``current_user`` / ``require_role`` / the company filter read those
claims and never hit the database, so the API scales horizontally with no shared session store.
Tokens expire (``jwt_expiry_minutes``); a revoked/deactivated user loses access at expiry.
"""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    """Return a salted bcrypt hash of the password."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


class TokenError(Exception):
    """Raised when a JWT is missing, malformed, expired or has a bad signature."""


def create_access_token(
    *,
    user_id: int,
    organization_id: int,
    role: str,
    approver_level: str | None = None,
    email: str | None = None,
    expires_minutes: int | None = None,
) -> str:
    """Issue a signed access token. ``sub`` is the user id; identity claims ride along."""
    now = datetime.now(UTC)
    minutes = settings.jwt_expiry_minutes if expires_minutes is None else expires_minutes
    payload = {
        "sub": str(user_id),
        "org": organization_id,
        "role": role,
        "lvl": approver_level,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and verify a token. Raises :class:`TokenError` on any problem."""
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:  # expired, bad signature, malformed, ...
        raise TokenError(str(exc)) from exc
