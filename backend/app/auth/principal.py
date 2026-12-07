"""The authenticated principal — identity derived from a verified JWT, no DB read."""

from dataclasses import dataclass

from app.core.security import decode_token


@dataclass(frozen=True)
class Principal:
    """Who is making the request, reconstructed from JWT claims."""

    user_id: int
    organization_id: int
    role: str
    approver_level: str | None
    email: str | None

    @classmethod
    def from_token(cls, token: str) -> "Principal":
        """Decode a verified token into a Principal. Raises ``TokenError`` on any problem."""
        claims = decode_token(token)
        return cls(
            user_id=int(claims["sub"]),
            organization_id=int(claims["org"]),
            role=str(claims["role"]),
            approver_level=claims.get("lvl"),
            email=claims.get("email"),
        )
