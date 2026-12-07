"""Shared pagination for every list endpoint.

One helper so pagination is identical everywhere: ``page`` (1-based) and ``page_size`` (capped at
:data:`MAX_PAGE_SIZE`) in, a :class:`Page` envelope out. Endpoints pass a SQLAlchemy ``select``;
:func:`paginate` runs a ``COUNT`` plus the windowed query and fills in ``total`` / ``total_pages``.
"""

from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


class PageParams(BaseModel):
    page: int = 1
    page_size: int = DEFAULT_PAGE_SIZE

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> PageParams:
    """FastAPI dependency: validated, capped pagination query params."""
    return PageParams(page=page, page_size=page_size)


PageParamsDep = Annotated[PageParams, Depends(page_params)]


class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


def paginate(db: Session, stmt: Select, params: PageParams) -> tuple[list, int, int]:
    """Run COUNT + windowed query for ``stmt``. Returns ``(rows, total, total_pages)``.

    The caller maps ``rows`` to its response schema and wraps them in :class:`Page`.
    """
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.offset(params.offset).limit(params.page_size)).all())
    total_pages = (total + params.page_size - 1) // params.page_size if total else 0
    return rows, total, total_pages
