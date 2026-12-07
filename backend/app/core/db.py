"""Database engine, session factory, declarative base and shared column helpers.

A single connection pool (SQLAlchemy QueuePool) is configured here so the
stateless backend can scale horizontally. ``get_db`` yields a session (FastAPI dependency).
"""

from collections.abc import Generator
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import settings

# Money is always NUMERIC(14,2) ↔ Decimal. Never float.
MONEY = Numeric(14, 2)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class TimestampMixin:
    """Adds a server-set ``created_at`` to a model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def money_column(**kwargs) -> Mapped[Decimal]:
    """Convenience for a NUMERIC(14,2) money column."""
    return mapped_column(MONEY, **kwargs)


engine = create_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: yield a database session and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
