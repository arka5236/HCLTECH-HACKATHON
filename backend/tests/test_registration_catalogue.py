"""Phase 4 — registration validation and company-scoped catalogue (acceptance §1, §2, §4)."""

from app.core.enums import Role
from app.core.security import create_access_token
from tests.conftest import requires_db

VALID_REG = {
    "legalName": "Northwind Supplies Pvt Ltd",
    "gstin": "29NRTWD1234N1Z8",
    "pan": "NRTWD1234N",
    "adminName": "Asha Nair",
    "adminEmail": "asha.nair@northwind.example",
    "adminPassword": "Secret@123",
}


def _buyer_headers(org: int) -> dict:
    token = create_access_token(
        user_id=1, organization_id=org, role=Role.BUYER.value, email="b@x.example"
    )
    return {"Authorization": f"Bearer {token}"}


# ---- registration (acceptance §1, §2) ----


@requires_db
def test_register_valid_company_pending(api):
    r = api.post("/api/v1/register", json=VALID_REG)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["organization"]["status"] == "PENDING_VERIFICATION"
    assert body["organization"]["gstin"] == "29NRTWD1234N1Z8"
    assert body["adminUserId"] > 0


@requires_db
def test_register_duplicate_gstin_rejected(api):
    dup = {**VALID_REG, "gstin": "36ABCDE1234F1Z5", "pan": "ABCDE1234F",
           "adminEmail": "dup@northwind.example"}
    r = api.post("/api/v1/register", json=dup)
    assert r.status_code == 409
    assert r.json()["code"] == "duplicate_gstin"


@requires_db
def test_register_14_char_gstin_rejected(api):
    bad = {**VALID_REG, "gstin": "29NRTWD1234N1Z"}  # 14 chars
    r = api.post("/api/v1/register", json=bad)
    assert r.status_code == 422
    assert any(fe["field"] == "gstin" for fe in r.json()["field_errors"])


@requires_db
def test_register_pan_mismatch_rejected(api):
    bad = {**VALID_REG, "pan": "ZZZZZ9999Z"}  # does not match GSTIN[2:12]
    r = api.post("/api/v1/register", json=bad)
    assert r.status_code == 422
    assert any(fe["field"] == "pan" for fe in r.json()["field_errors"])


# ---- catalogue isolation (acceptance §4) ----


def _org_id(api, email: str) -> int:
    # helper: resolve a seeded user's org by logging in
    r = api.post("/api/v1/auth/login", json={"email": email, "password": "Demo@1234"})
    assert r.status_code == 200, r.text
    return r.json()["user"]["organizationId"]


@requires_db
def test_vl14_price_differs_by_company(api):
    meridian_org = _org_id(api, "rohan.mehta@meridian-ind.example")
    zenith_org = _org_id(api, "anand.kulkarni@zenith-tex.example")

    m = api.get("/api/v1/catalogue?qty=1", headers=_buyer_headers(meridian_org))
    z = api.get("/api/v1/catalogue?qty=1", headers=_buyer_headers(zenith_org))
    assert m.status_code == 200 and z.status_code == 200

    def vl14(resp):
        return next(i for i in resp.json()["items"] if i["sku"] == "VL-14")

    assert vl14(m)["unitPrice"] == "54900.00"
    assert vl14(z)["unitPrice"] == "55900.00"


@requires_db
def test_catalogue_tier_price_at_qty(api):
    org = _org_id(api, "rohan.mehta@meridian-ind.example")
    r = api.get("/api/v1/catalogue?qty=20", headers=_buyer_headers(org))
    vl14 = next(i for i in r.json()["items"] if i["sku"] == "VL-14")
    assert vl14["unitPrice"] == "52700.00"
    assert vl14["onContract"] is True
    # Zenith has no DK-C1 contract, but Meridian does — Meridian sees it on-contract.
    dock = next(i for i in r.json()["items"] if i["sku"] == "DK-C1")
    assert dock["unitPrice"] == "7500.00"


@requires_db
def test_catalogue_requires_auth(api):
    r = api.get("/api/v1/catalogue")
    assert r.status_code == 401
