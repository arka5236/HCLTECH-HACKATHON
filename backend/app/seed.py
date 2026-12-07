"""Seed the demo dataset (synthetic) from the hackathon brief, section 2.12.

Run with:  python -m app.seed
Resets demo data each run (deletes business rows except the append-only audit_log, then re-inserts).
All numbers here are the exact figures the acceptance scenarios check.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import delete

from app.ai.models import AiInteraction, DocumentChunk, KnowledgeDocument
from app.approval.models import ApprovalRule, ApprovalStep
from app.auth.models import AppUser
from app.catalogue.models import Product, Supplier
from app.contract.models import Contract, ContractPrice
from app.core.db import SessionLocal
from app.core.enums import (
    ApproverLevel,
    ContractStatus,
    InvoiceStatus,
    OrgStatus,
    PurchaseOrderStatus,
    RequisitionStatus,
    Role,
)
from app.core.security import hash_password
from app.invoice.models import Invoice, InvoiceLine
from app.organization.models import CostCenter, Organization
from app.purchase_order.models import PurchaseOrder, PurchaseOrderLine
from app.receipt.models import GoodsReceipt, GoodsReceiptLine
from app.requisition.models import Requisition, RequisitionLine

DEMO_PASSWORD = "Demo@1234"
CONTRACT_FROM = date(2026, 1, 1)
CONTRACT_TO = date(2026, 12, 31)

# Tables cleared on reseed (children first). audit_log is append-only and never touched here.
_CLEAR_ORDER = [
    InvoiceLine, Invoice,
    GoodsReceiptLine, GoodsReceipt,
    PurchaseOrderLine, PurchaseOrder,
    ApprovalStep, RequisitionLine, Requisition,
    ContractPrice, Contract,
    DocumentChunk, KnowledgeDocument, AiInteraction,
    Product, CostCenter, AppUser, Supplier, Organization,
    ApprovalRule,
]


def _clear(db) -> None:
    for model in _CLEAR_ORDER:
        db.execute(delete(model))
    db.flush()


def seed() -> None:
    db = SessionLocal()
    try:
        _clear(db)

        # --- Suppliers ---
        supplier = Supplier(
            name="ProcureHub Trade Pvt Ltd", gstin="36PHTPL1234A1Z0", lead_time_days=5
        )
        db.add(supplier)
        db.flush()

        # --- Organizations ---
        meridian = Organization(
            org_code="MI-00418",
            legal_name="Meridian Industries Private Limited",
            company_type="Private limited company",
            gstin="36ABCDE1234F1Z5",
            pan="ABCDE1234F",
            state="Telangana",
            address="Plot 14, Phase 2, Hitech City, Hyderabad",
            status=OrgStatus.ACTIVE,
            payment_terms="Net 30",
            credit_limit=Decimal("5000000.00"),
        )
        zenith = Organization(
            org_code="ZT-00207",
            legal_name="Zenith Textiles",
            company_type="Private limited company",
            gstin="27ZENIT1234Z1Z5",
            pan="ZENIT1234Z",
            state="Maharashtra",
            status=OrgStatus.ACTIVE,
            payment_terms="Net 45",
            credit_limit=Decimal("4000000.00"),
        )
        db.add_all([meridian, zenith])
        db.flush()

        # --- Cost centres (Meridian) ---
        cc_pun = CostCenter(
            organization_id=meridian.id, code="CC-PUN-IT", name="Pune IT",
            annual_budget=Decimal("5000000.00"), spent=Decimal("3150000.00"),  # remaining 18,50,000
        )
        cc_hyd = CostCenter(
            organization_id=meridian.id, code="CC-HYD-OPS", name="Hyderabad Operations",
            annual_budget=Decimal("4000000.00"), spent=Decimal("1000000.00"),
        )
        db.add_all([cc_pun, cc_hyd])
        db.flush()

        # --- Users (password Demo@1234) ---
        pw = hash_password(DEMO_PASSWORD)
        users = [
            AppUser(organization_id=meridian.id, name="Rohan Mehta",
                    email="rohan.mehta@meridian-ind.example", mobile="9876543210",
                    password_hash=pw, role=Role.BUYER),  # CC-PUN-IT, main demo user
            AppUser(organization_id=meridian.id, name="Meera Pillai",
                    email="meera.pillai@meridian-ind.example", mobile="9876543211",
                    password_hash=pw, role=Role.BUYER),  # CC-HYD-OPS
            AppUser(organization_id=meridian.id, name="Suresh Menon",
                    email="suresh.menon@meridian-ind.example", mobile="9876543212",
                    password_hash=pw, role=Role.APPROVER, approver_level=ApproverLevel.DEPT_HEAD),
            AppUser(organization_id=meridian.id, name="Kavita Rao",
                    email="kavita.rao@meridian-ind.example", mobile="9876543213",
                    password_hash=pw, role=Role.APPROVER,
                    approver_level=ApproverLevel.FINANCE_CONTROLLER),
            AppUser(organization_id=meridian.id, name="Neeraj Bhat",
                    email="neeraj.bhat@meridian-ind.example", mobile="9876543214",
                    password_hash=pw, role=Role.FINANCE),
            AppUser(organization_id=meridian.id, name="Vikram Shah",
                    email="vikram.shah@meridian-ind.example", mobile="9876543215",
                    password_hash=pw, role=Role.PROCUREMENT_MANAGER),
            AppUser(organization_id=meridian.id, name="Meridian Admin",
                    email="admin@meridian-ind.example", mobile="9876543216",
                    password_hash=pw, role=Role.ADMIN),
            AppUser(organization_id=zenith.id, name="Anand Kulkarni",
                    email="anand.kulkarni@zenith-tex.example", mobile="9876540000",
                    password_hash=pw, role=Role.BUYER),  # for isolation tests
        ]
        db.add_all(users)
        db.flush()
        meera = next(u for u in users if u.email == "meera.pillai@meridian-ind.example")

        # --- Products (shared master catalogue) ---
        products = [
            Product(sku="VL-14", name="Vertex Business Laptop 14", category="Laptops",
                    specifications="16 GB RAM, 512 GB SSD, 3-year on-site warranty",
                    list_price=Decimal("62000.00"), stock=120, lead_time_days=3),
            Product(sku="CV-24", name="ClearView 24 Monitor", category="Monitors",
                    specifications="24-inch IPS, Full HD",
                    list_price=Decimal("10900.00"), stock=85, lead_time_days=3),
            Product(sku="DK-C1", name="DockPro USB-C Dock", category="Docks and accessories",
                    specifications="Dual display, 100 W charging",
                    list_price=Decimal("8900.00"), stock=40, lead_time_days=5),
            Product(sku="EL-T2", name="ErgoLite Task Chair", category="Furniture",
                    specifications="Mesh back, 5-year warranty",
                    list_price=Decimal("7400.00"), stock=12, lead_time_days=10),
            Product(sku="PP-A4", name="PaperPlus A4 75 gsm, box of 5 reams", category="Stationery",
                    specifications="80 GSM, 2500 sheets, consumable",
                    list_price=Decimal("1190.00"), stock=860, lead_time_days=3),
            Product(sku="HS-H200", name="ClearTalk H200 headset", category="Accessories",
                    specifications="USB headset with mic",
                    list_price=Decimal("3900.00"), stock=60, lead_time_days=4),
        ]
        db.add_all(products)
        db.flush()

        # --- Contracts ---
        meridian_contract = Contract(
            organization_id=meridian.id, supplier_id=supplier.id, contract_no="CTR-MI-2026",
            valid_from=CONTRACT_FROM, valid_to=CONTRACT_TO, payment_terms="Net 30",
            status=ContractStatus.ACTIVE,
        )
        zenith_contract = Contract(
            organization_id=zenith.id, supplier_id=supplier.id, contract_no="CTR-ZT-2026",
            valid_from=CONTRACT_FROM, valid_to=CONTRACT_TO, payment_terms="Net 45",
            status=ContractStatus.ACTIVE,
        )
        db.add_all([meridian_contract, zenith_contract])
        db.flush()

        # --- Contract prices (volume tiers) ---
        # (sku, [(min_qty, unit_price), ...])
        meridian_tiers = {
            "VL-14": [(1, "54900"), (10, "52700"), (50, "50500")],
            "CV-24": [(1, "9400"), (10, "8900"), (50, "8500")],
            "DK-C1": [(1, "7900"), (10, "7500"), (50, "7200")],
            "EL-T2": [(1, "6600"), (10, "6200"), (50, "5900")],
            "PP-A4": [(1, "1120"), (50, "1050")],
            "HS-H200": [(1, "3450")],
        }
        for sku, tiers in meridian_tiers.items():
            for min_qty, price in tiers:
                db.add(ContractPrice(
                    organization_id=meridian.id, contract_id=meridian_contract.id, sku=sku,
                    min_qty=min_qty, unit_price=Decimal(price),
                    valid_from=CONTRACT_FROM, valid_to=CONTRACT_TO,
                ))
        # Zenith has a different VL-14 price list (isolation test).
        for min_qty, price in [(1, "55900"), (10, "53900"), (50, "51900")]:
            db.add(ContractPrice(
                organization_id=zenith.id, contract_id=zenith_contract.id, sku="VL-14",
                min_qty=min_qty, unit_price=Decimal(price),
                valid_from=CONTRACT_FROM, valid_to=CONTRACT_TO,
            ))

        # --- Approval matrix (version 2026.2, values exclude GST) ---
        db.add_all([
            ApprovalRule(version="2026.2", min_value=Decimal("0.00"),
                         max_value=Decimal("50000.00"), approver_levels=""),
            ApprovalRule(version="2026.2", min_value=Decimal("50000.01"),
                         max_value=Decimal("500000.00"), approver_levels="DEPT_HEAD"),
            ApprovalRule(version="2026.2", min_value=Decimal("500000.01"),
                         max_value=Decimal("2500000.00"),
                         approver_levels="DEPT_HEAD,FINANCE_CONTROLLER"),
            ApprovalRule(version="2026.2", min_value=Decimal("2500000.01"),
                         max_value=None, approver_levels="DEPT_HEAD,FINANCE_CONTROLLER,CFO"),
        ])
        db.flush()

        _seed_three_way_match(db, meridian, supplier, meera)

        # Ingest the AI-B knowledge base (embeds with the configured embedder; mock offline).
        from app.ai.ingest import ingest_all

        chunks = ingest_all(db)

        db.commit()
        print(f"Seed complete. Ingested {chunks} knowledge-base chunks.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _seed_three_way_match(db, meridian, supplier, meera) -> None:
    """Historical REQ-2026-0431 -> PO-MI-26-00794, GRNs and three invoices (brief 2.12)."""
    cc_hyd = db.query(CostCenter).filter_by(organization_id=meridian.id, code="CC-HYD-OPS").one()

    req = Requisition(
        req_no="REQ-2026-0431", organization_id=meridian.id, requester_id=meera.id,
        cost_center_id=cc_hyd.id, delivery_location="Hyderabad Office",
        required_by=date(2026, 11, 20), justification="Hyderabad office expansion",
        status=RequisitionStatus.ORDERED,
        subtotal=Decimal("1506000.00"), gst=Decimal("271080.00"), total=Decimal("1777080.00"),
    )
    db.add(req)
    db.flush()
    for sku, qty, price in [
        ("VL-14", 20, "52700"), ("CV-24", 20, "8900"),
        ("DK-C1", 20, "7500"), ("EL-T2", 20, "6200"),
    ]:
        db.add(RequisitionLine(requisition_id=req.id, sku=sku, quantity=qty,
                               unit_price=Decimal(price),
                               line_total=Decimal(price) * qty))

    po = PurchaseOrder(
        po_no="PO-MI-26-00794", organization_id=meridian.id, requisition_id=req.id,
        supplier_id=supplier.id, status=PurchaseOrderStatus.PARTLY_RECEIVED,
        payment_terms="Net 30",
    )
    db.add(po)
    db.flush()
    po_lines = {}
    for sku, qty, price, promised in [
        ("VL-14", 20, "52700", date(2026, 11, 14)),
        ("CV-24", 20, "8900", date(2026, 11, 14)),
        ("DK-C1", 20, "7500", date(2026, 11, 14)),
        ("EL-T2", 20, "6200", date(2026, 12, 5)),
    ]:
        line = PurchaseOrderLine(purchase_order_id=po.id, sku=sku, qty_ordered=qty,
                                 unit_price=Decimal(price), promised_date=promised)
        db.add(line)
        db.flush()
        po_lines[sku] = line

    # GRN-26-0211 (16 Nov): 60 units — VL-14 20, CV-24 20, DK-C1 20.
    grn1 = GoodsReceipt(grn_no="GRN-26-0211", organization_id=meridian.id, po_id=po.id,
                        received_at=None)
    db.add(grn1)
    db.flush()
    for sku in ("VL-14", "CV-24", "DK-C1"):
        db.add(GoodsReceiptLine(goods_receipt_id=grn1.id, po_line_id=po_lines[sku].id,
                                sku=sku, qty_received=20, qty_damaged=0))
    # GRN-26-0219 (22 Nov): 12 chairs (8 on backorder).
    grn2 = GoodsReceipt(grn_no="GRN-26-0219", organization_id=meridian.id, po_id=po.id,
                        received_at=None)
    db.add(grn2)
    db.flush()
    db.add(GoodsReceiptLine(goods_receipt_id=grn2.id, po_line_id=po_lines["EL-T2"].id,
                            sku="EL-T2", qty_received=12, qty_damaged=0))

    # Invoices (expected three-way-match results, brief 2.12).
    inv1 = Invoice(invoice_no="INV-26-7731", organization_id=meridian.id, po_id=po.id,
                   supplier_id=supplier.id, issue_date=date(2026, 11, 20),
                   due_date=date(2026, 12, 23), amount=Decimal("1453760.00"),
                   status=InvoiceStatus.MATCHED)
    db.add(inv1)
    db.flush()
    db.add_all([
        InvoiceLine(invoice_id=inv1.id, sku="VL-14", quantity=20, unit_price=Decimal("52700")),
        InvoiceLine(invoice_id=inv1.id, sku="CV-24", quantity=20, unit_price=Decimal("8900")),
    ])

    inv2 = Invoice(invoice_no="INV-26-7742", organization_id=meridian.id, po_id=po.id,
                   supplier_id=supplier.id, issue_date=date(2026, 11, 20),
                   due_date=date(2026, 12, 24), amount=Decimal("180540.00"),
                   status=InvoiceStatus.ON_HOLD, variance_pct=Decimal("2.000"),
                   hold_reason="Unit price 7650 vs PO 7500 (+2.0%) exceeds 1% tolerance")
    db.add(inv2)
    db.flush()
    db.add(InvoiceLine(invoice_id=inv2.id, sku="DK-C1", quantity=20, unit_price=Decimal("7650")))

    inv3 = Invoice(invoice_no="INV-26-7758", organization_id=meridian.id, po_id=po.id,
                   supplier_id=supplier.id, issue_date=date(2026, 11, 20),
                   due_date=date(2026, 12, 25), amount=Decimal("87792.00"),
                   status=InvoiceStatus.MATCHED_PARTIAL)
    db.add(inv3)
    db.flush()
    db.add(InvoiceLine(invoice_id=inv3.id, sku="EL-T2", quantity=12, unit_price=Decimal("6200")))


if __name__ == "__main__":
    seed()
