"""Phase 4 — goods receipt, three-way match, release, audit viewer (acceptance §11, §12)."""

from sqlalchemy import select

from app.purchase_order.models import PurchaseOrder, PurchaseOrderLine
from tests.conftest import requires_db

pytestmark = requires_db

ROHAN = "rohan.mehta@meridian-ind.example"   # BUYER (can receive)
NEERAJ = "neeraj.bhat@meridian-ind.example"  # FINANCE (invoices, audit)
PO_NO = "PO-MI-26-00794"


def _login(api, email: str) -> dict:
    r = api.post("/api/v1/auth/login", json={"email": email, "password": "Demo@1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


def _po(db) -> PurchaseOrder:
    return db.scalar(select(PurchaseOrder).where(PurchaseOrder.po_no == PO_NO))


def _po_line(db, po_id: int, sku: str) -> PurchaseOrderLine:
    return db.scalar(
        select(PurchaseOrderLine).where(
            PurchaseOrderLine.purchase_order_id == po_id, PurchaseOrderLine.sku == sku
        )
    )


# ---- goods receipt (acceptance §11) ----


def test_receive_remaining_chairs_marks_po_received(api, db):
    po = _po(db)
    el = _po_line(db, po.id, "EL-T2")  # 12 of 20 already received in seed
    headers = _login(api, ROHAN)
    r = api.post(f"/api/v1/purchase-orders/{po.id}/receipts",
                 json={"lines": [{"poLineId": el.id, "qtyReceived": 8}]}, headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    line = next(line for line in body["lines"] if line["sku"] == "EL-T2")
    assert line["totalReceived"] == 20
    assert line["backorder"] == 0
    assert body["poStatus"] == "RECEIVED"
    assert body["grnNo"].startswith("GRN-")


def test_over_receipt_rejected(api, db):
    po = _po(db)
    el = _po_line(db, po.id, "EL-T2")
    headers = _login(api, ROHAN)
    r = api.post(f"/api/v1/purchase-orders/{po.id}/receipts",
                 json={"lines": [{"poLineId": el.id, "qtyReceived": 9}]}, headers=headers)
    assert r.status_code == 409
    assert r.json()["code"] == "over_receipt"


def test_receipt_idempotency_key_replays(api, db):
    po = _po(db)
    el = _po_line(db, po.id, "EL-T2")
    headers = {**_login(api, ROHAN), "Idempotency-Key": "grn-key-123"}
    body = {"lines": [{"poLineId": el.id, "qtyReceived": 4}]}
    first = api.post(f"/api/v1/purchase-orders/{po.id}/receipts", json=body, headers=headers)
    second = api.post(f"/api/v1/purchase-orders/{po.id}/receipts", json=body, headers=headers)
    assert first.status_code == 201 and second.status_code == 201
    assert second.json()["idempotentReplay"] is True
    assert first.json()["grnNo"] == second.json()["grnNo"]
    # The replay did not double-count: 12 (seed) + 4 = 16, not 20.
    line = next(line for line in second.json()["lines"] if line["sku"] == "EL-T2")
    assert line["totalReceived"] == 16


# ---- three-way match (acceptance §12) ----


def test_invoice_dock_overprice_on_hold(api, db):
    po = _po(db)
    headers = _login(api, NEERAJ)
    r = api.post(f"/api/v1/purchase-orders/{po.id}/invoices",
                 json={"lines": [{"sku": "DK-C1", "quantity": 20, "unitPrice": "7650"}]},
                 headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "ON_HOLD"
    assert body["variancePct"] == "2.000"
    assert body["holdReason"] and "DK-C1" in body["holdReason"]


def test_invoice_matched(api, db):
    po = _po(db)
    headers = _login(api, NEERAJ)
    r = api.post(f"/api/v1/purchase-orders/{po.id}/invoices",
                 json={"lines": [{"sku": "VL-14", "quantity": 20, "unitPrice": "52700"}]},
                 headers=headers)
    body = r.json()
    assert body["status"] == "MATCHED"
    # VL-14 subtotal 1,054,000 + 18% GST = 1,243,720.
    assert body["amount"] == "1243720.00"


def test_invoice_partial_delivery(api, db):
    po = _po(db)
    headers = _login(api, NEERAJ)
    r = api.post(f"/api/v1/purchase-orders/{po.id}/invoices",
                 json={"lines": [{"sku": "EL-T2", "quantity": 12, "unitPrice": "6200"}]},
                 headers=headers)
    assert r.json()["status"] == "MATCHED_PARTIAL"


def test_release_held_invoice(api, db):
    po = _po(db)
    headers = _login(api, NEERAJ)
    held = api.post(f"/api/v1/purchase-orders/{po.id}/invoices",
                    json={"lines": [{"sku": "DK-C1", "quantity": 20, "unitPrice": "7650"}]},
                    headers=headers).json()
    r = api.post(f"/api/v1/invoices/{held['id']}/release", headers=headers)
    assert r.status_code == 200
    assert r.json()["status"] == "MATCHED"
    assert r.json()["holdReason"] is None


# ---- audit viewer ----


def test_audit_records_hold_and_masks(api, db):
    po = _po(db)
    finance = _login(api, NEERAJ)
    api.post(f"/api/v1/purchase-orders/{po.id}/invoices",
             json={"lines": [{"sku": "DK-C1", "quantity": 20, "unitPrice": "7650"}]},
             headers=finance)
    r = api.get("/api/v1/audit?action=INVOICE_HELD", headers=finance)
    assert r.status_code == 200
    assert r.json()["total"] >= 1
    assert r.json()["items"][0]["action"] == "INVOICE_HELD"


def test_audit_requires_privileged_role(api):
    r = api.get("/api/v1/audit", headers=_login(api, ROHAN))  # buyer
    assert r.status_code == 403


def test_audit_csv_export(api):
    r = api.get("/api/v1/audit/export", headers=_login(api, NEERAJ))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "action" in r.text.splitlines()[0]
