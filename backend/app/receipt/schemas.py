"""Goods-receipt request/response models."""

from pydantic import Field

from app.core.schemas import CamelModel


class ReceiptLineIn(CamelModel):
    po_line_id: int
    qty_received: int = Field(ge=0)
    qty_damaged: int = Field(ge=0, default=0)


class ReceiptCreate(CamelModel):
    lines: list[ReceiptLineIn] = Field(min_length=1)


class ReceiptLineOut(CamelModel):
    po_line_id: int
    sku: str
    qty_received: int
    qty_damaged: int
    total_received: int  # cumulative across all GRNs for this PO line
    qty_ordered: int
    backorder: int


class ReceiptOut(CamelModel):
    id: int
    grn_no: str
    po_id: int
    po_status: str
    idempotent_replay: bool = False
    lines: list[ReceiptLineOut] = []
