"""Catalogue route — company-scoped product list with the caller's contract prices."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser
from app.catalogue.schemas import CatalogueItemOut
from app.catalogue.service import catalogue_for_org
from app.core.db import get_db
from app.core.pagination import Page, PageParamsDep

router = APIRouter(prefix="/api/v1/catalogue", tags=["catalogue"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=Page[CatalogueItemOut])
def list_catalogue(
    user: CurrentUser,
    db: DbSession,
    params: PageParamsDep,
    qty: Annotated[int, Query(ge=1)] = 1,
) -> Page[CatalogueItemOut]:
    """List products priced for the caller's organization at the given quantity."""
    items = catalogue_for_org(db, user.organization_id, qty, date.today())
    total = len(items)
    window = items[params.offset: params.offset + params.page_size]
    total_pages = (total + params.page_size - 1) // params.page_size if total else 0
    return Page[CatalogueItemOut](
        items=window, page=params.page, page_size=params.page_size,
        total=total, total_pages=total_pages,
    )
