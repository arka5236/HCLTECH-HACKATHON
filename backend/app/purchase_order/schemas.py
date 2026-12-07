"""Purchase-order response models."""

from datetime import datetime

from app.core.schemas import CamelModel, Money


class PurchaseOrderLineOut(CamelModel):
    sku: str
    qty_ordered: int
    unit_price: Money


class PurchaseOrderOut(CamelModel):
    id: int
    po_no: str
    requisition_id: int
    supplier_id: int
    status: str
    payment_terms: str
    issued_at: datetime | None = None
    lines: list[PurchaseOrderLineOut] = []
