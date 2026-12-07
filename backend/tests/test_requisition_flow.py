"""Phase 4 — requisition → budget → approval → PO (acceptance §5-§10).

Runs against the seeded DB inside a rolled-back transaction.
"""

from sqlalchemy import select

from app.organization.models import CostCenter
from tests.conftest import requires_db

pytestmark = requires_db


def _login(api, email: str) -> dict:
    r = api.post("/api/v1/auth/login", json={"email": email, "password": "Demo@1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


def _cc_id(db, code: str) -> int:
    return db.scalar(select(CostCenter.id).where(CostCenter.code == code))


ROHAN = "rohan.mehta@meridian-ind.example"   # BUYER, CC-PUN-IT
SURESH = "suresh.menon@meridian-ind.example"  # APPROVER, DEPT_HEAD
KAVITA = "kavita.rao@meridian-ind.example"    # APPROVER, FINANCE_CONTROLLER

FOUR_LINES = [
    {"sku": "VL-14", "quantity": 20},
    {"sku": "CV-24", "quantity": 20},
    {"sku": "DK-C1", "quantity": 20},
    {"sku": "EL-T2", "quantity": 20},
]


def _create(api, headers, cc_id, lines) -> dict:
    r = api.post("/api/v1/requisitions",
                 json={"costCenterId": cc_id, "lines": lines}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ---- pricing + totals (acceptance §5) ----


def test_requisition_prices_and_totals(api, db):
    headers = _login(api, ROHAN)
    req = _create(api, headers, _cc_id(db, "CC-PUN-IT"), FOUR_LINES)
    assert req["subtotal"] == "1506000.00"
    assert req["gst"] == "271080.00"
    assert req["total"] == "1777080.00"
    prices = {line["sku"]: line["unitPrice"] for line in req["lines"]}
    assert prices == {"VL-14": "52700.00", "CV-24": "8900.00",
                      "DK-C1": "7500.00", "EL-T2": "6200.00"}


# ---- budget + route (acceptance §6) ----


def test_submit_within_budget_routes_dept_then_finance(api, db):
    headers = _login(api, ROHAN)
    req = _create(api, headers, _cc_id(db, "CC-PUN-IT"), FOUR_LINES)
    r = api.post(f"/api/v1/requisitions/{req['id']}/submit", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["autoApproved"] is False
    assert body["approverLevels"] == ["DEPT_HEAD", "FINANCE_CONTROLLER"]
    assert body["budget"]["withinBudget"] is True
    assert body["budget"]["remainingAfter"] == "344000.00"
    assert body["requisition"]["status"] == "SUBMITTED"
    assert body["poNo"] is None


# ---- over budget blocked (acceptance §7) ----


def test_submit_over_budget_blocked(api, db):
    headers = _login(api, ROHAN)
    req = _create(api, headers, _cc_id(db, "CC-PUN-IT"), [{"sku": "VL-14", "quantity": 40}])
    assert req["subtotal"] == "2108000.00"
    r = api.post(f"/api/v1/requisitions/{req['id']}/submit", headers=headers)
    assert r.status_code == 409
    assert r.json()["code"] == "budget_exceeded"


# ---- auto-approval (acceptance §10) ----


def test_four_chairs_auto_approved(api, db):
    headers = _login(api, ROHAN)
    req = _create(api, headers, _cc_id(db, "CC-PUN-IT"), [{"sku": "EL-T2", "quantity": 4}])
    assert req["subtotal"] == "26400.00"
    r = api.post(f"/api/v1/requisitions/{req['id']}/submit", headers=headers)
    body = r.json()
    assert body["autoApproved"] is True
    assert body["poNo"] is not None
    assert body["requisition"]["status"] == "ORDERED"


# ---- sequential two-step approval (acceptance §8) ----


def test_two_step_approval_issues_po(api, db):
    buyer = _login(api, ROHAN)
    req = _create(api, buyer, _cc_id(db, "CC-PUN-IT"), FOUR_LINES)
    req_id = req["id"]
    api.post(f"/api/v1/requisitions/{req_id}/submit", headers=buyer)

    suresh = _login(api, SURESH)
    kavita = _login(api, KAVITA)

    # Finance controller sees nothing yet (step 1 still pending).
    assert api.get("/api/v1/approvals", headers=kavita).json() == []

    step1 = next(s for s in api.get("/api/v1/approvals", headers=suresh).json()
                 if s["reqNo"] == req["reqNo"])
    r1 = api.post(f"/api/v1/approvals/{step1['id']}/decide",
                  json={"decision": "APPROVED"}, headers=suresh)
    assert r1.status_code == 200
    assert r1.json()["requisitionStatus"] == "SUBMITTED"  # not final yet
    assert r1.json()["poNo"] is None

    step2 = next(s for s in api.get("/api/v1/approvals", headers=kavita).json()
                 if s["reqNo"] == req["reqNo"])
    r2 = api.post(f"/api/v1/approvals/{step2['id']}/decide",
                  json={"decision": "APPROVED"}, headers=kavita)
    assert r2.status_code == 200
    assert r2.json()["requisitionStatus"] == "ORDERED"
    assert r2.json()["poNo"] is not None


# ---- guards (acceptance §3, §8, §9) ----


def test_buyer_cannot_access_approvals(api):
    r = api.get("/api/v1/approvals", headers=_login(api, ROHAN))
    assert r.status_code == 403


def test_wrong_level_cannot_decide_step(api, db):
    buyer = _login(api, ROHAN)
    req = _create(api, buyer, _cc_id(db, "CC-PUN-IT"), FOUR_LINES)
    api.post(f"/api/v1/requisitions/{req['id']}/submit", headers=buyer)
    suresh = _login(api, SURESH)
    kavita = _login(api, KAVITA)
    step1 = next(s for s in api.get("/api/v1/approvals", headers=suresh).json()
                 if s["reqNo"] == req["reqNo"])
    # Finance controller is not the required level for step 1 (DEPT_HEAD).
    r = api.post(f"/api/v1/approvals/{step1['id']}/decide",
                 json={"decision": "APPROVED"}, headers=kavita)
    assert r.status_code == 403


def test_reject_requires_comment(api, db):
    buyer = _login(api, ROHAN)
    req = _create(api, buyer, _cc_id(db, "CC-PUN-IT"), FOUR_LINES)
    api.post(f"/api/v1/requisitions/{req['id']}/submit", headers=buyer)
    suresh = _login(api, SURESH)
    step1 = next(s for s in api.get("/api/v1/approvals", headers=suresh).json()
                 if s["reqNo"] == req["reqNo"])
    bad = api.post(f"/api/v1/approvals/{step1['id']}/decide",
                   json={"decision": "REJECTED"}, headers=suresh)
    assert bad.status_code == 422
    assert bad.json()["code"] == "comment_required"
    ok = api.post(f"/api/v1/approvals/{step1['id']}/decide",
                  json={"decision": "REJECTED", "comment": "Not this quarter"}, headers=suresh)
    assert ok.status_code == 200
    assert ok.json()["requisitionStatus"] == "REJECTED"


# ---- fake SKU rejected by code ----


def test_fake_sku_rejected(api, db):
    headers = _login(api, ROHAN)
    r = api.post("/api/v1/requisitions",
                 json={"costCenterId": _cc_id(db, "CC-PUN-IT"),
                       "lines": [{"sku": "FAKE-999", "quantity": 1}]},
                 headers=headers)
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_sku"
