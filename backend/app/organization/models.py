"""Organization (the tenant) and CostCenter (budget unit).

Every other business record carries ``organization_id``; the company filter scopes all queries
to the signed-in user's organization.
"""

from decimal import Decimal

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin, money_column
from app.core.enums import OrgStatus


class Organization(Base, TimestampMixin):
    __tablename__ = "organization"

    id: Mapped[int] = mapped_column(primary_key=True)
    org_code: Mapped[str] = mapped_column(String(20), unique=True)  # e.g. MI-00418
    legal_name: Mapped[str] = mapped_column(String(200))
    company_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    gstin: Mapped[str] = mapped_column(String(15), unique=True)
    pan: Mapped[str] = mapped_column(String(10))
    state: Mapped[str | None] = mapped_column(String(60), nullable=True)
    address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default=OrgStatus.PENDING_VERIFICATION)
    payment_terms: Mapped[str] = mapped_column(String(20), default="Net 30")
    credit_limit: Mapped[Decimal | None] = money_column(nullable=True)

    cost_centers: Mapped[list["CostCenter"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class CostCenter(Base, TimestampMixin):
    __tablename__ = "cost_center"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(100))
    annual_budget: Mapped[Decimal] = money_column()
    spent: Mapped[Decimal] = money_column(default=Decimal("0"))

    organization: Mapped["Organization"] = relationship(back_populates="cost_centers")

    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_costcenter_org_code"),)

    @property
    def remaining(self) -> Decimal:
        """Remaining budget = annual_budget - spent (spent includes committed POs)."""
        return self.annual_budget - self.spent
