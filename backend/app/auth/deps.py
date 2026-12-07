"""Auth dependencies: current user, role guard, and the ONE central company filter.

These are the cross-cutting access controls every protected endpoint composes. ``current_user``
turns the bearer token into a :class:`Principal`; ``require_role`` enforces role membership (403
on failure); ``current_org_id`` + ``scope_to_org`` are the single company filter — tenant queries
are scoped by the ``organization_id`` from the token, defined here once and never copied per
endpoint.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Select

from app.auth.principal import Principal
from app.core.errors import AppError
from app.core.security import TokenError

_bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    """Resolve the principal from the ``Authorization: Bearer`` header (401 if missing/bad)."""
    if creds is None or not creds.credentials:
        raise AppError("unauthenticated", "Authentication required", status_code=401)
    try:
        return Principal.from_token(creds.credentials)
    except (TokenError, KeyError, ValueError) as exc:
        raise AppError("invalid_token", "Invalid or expired token", status_code=401) from exc


CurrentUser = Annotated[Principal, Depends(current_user)]


def require_role(*roles: str):
    """Build a dependency that allows only the given roles (403 otherwise)."""

    allowed = {str(r) for r in roles}

    def _guard(user: CurrentUser) -> Principal:
        if user.role not in allowed:
            raise AppError(
                "forbidden",
                "You do not have permission to perform this action",
                status_code=403,
            )
        return user

    return _guard


def current_org_id(user: CurrentUser) -> int:
    """The caller's organization id — the sole source of tenant scope."""
    return user.organization_id


OrgId = Annotated[int, Depends(current_org_id)]


def scope_to_org(stmt: Select, model: type, org_id: int) -> Select:
    """Apply the company filter to a query: restrict ``model`` rows to the caller's organization."""
    return stmt.where(model.organization_id == org_id)
