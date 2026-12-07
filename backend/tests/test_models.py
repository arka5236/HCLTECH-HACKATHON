"""Phase 1 offline check: the ORM registry declares every expected table."""

from app.core.registry import Base

EXPECTED_TABLES = {
    "organization",
    "app_user",
    "cost_center",
    "supplier",
    "product",
    "contract",
    "contract_price",
    "requisition",
    "requisition_line",
    "approval_rule",
    "approval_step",
    "purchase_order",
    "purchase_order_line",
    "goods_receipt",
    "goods_receipt_line",
    "invoice",
    "invoice_line",
    "knowledge_document",
    "document_chunk",
    "ai_interaction",
    "audit_log",
}


def test_expected_tables_present():
    assert EXPECTED_TABLES <= set(Base.metadata.tables)
