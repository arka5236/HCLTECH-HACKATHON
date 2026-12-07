"""Phase 3 — auth, role guard, company filter, error shape, pagination.

Runs fully offline: no live database. The login route's credential check is stubbed; the role
guard, company filter and current-user resolution are exercised end-to-end with real JWTs against
a small app that installs the same middleware and error handlers as production.
"""

import time

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.auth import router as auth_router_module
from app.auth.deps import OrgId, current_user, require_role
from app.core.enums import ApproverLevel, Role
from app.core.errors import install_error_handlers
from app.core.middleware import REQUEST_ID_HEADER, RequestIDMiddleware
from app.core.pagination import PageParams, page_params
from app.core.security import (
    TokenError,
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.main import app as main_app

# ============================== password + token ============================================


def test_password_hash_roundtrip():
    h = hash_password("Demo@1234")
    assert h != "Demo@1234"
    assert verify_password("Demo@1234", h) is True
    assert verify_password("wrong", h) is False


def test_token_roundtrip_carries_claims():
    token = create_access_token(
        user_id=7, organization_id=3, role=Role.APPROVER.value,
        approver_level=ApproverLevel.DEPT_HEAD.value, email="a@b.example",
    )
    claims = decode_token(token)
    assert claims["sub"] == "7"
    assert claims["org"] == 3
    assert claims["role"] == Role.APPROVER.value
    assert claims["lvl"] == ApproverLevel.DEPT_HEAD.value


def test_expired_token_rejected():
    token = create_access_token(
        user_id=1, organization_id=1, role=Role.BUYER.value, expires_minutes=-1
    )
    time.sleep(0.01)
    with pytest.raises(TokenError):
        decode_token(token)


def test_tampered_token_rejected():
    token = create_access_token(user_id=1, organization_id=1, role=Role.BUYER.value)
    with pytest.raises(TokenError):
        decode_token(token + "x")


# ============================== a small app that reuses the real deps =========================


def _guarded_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestIDMiddleware)
    install_error_handlers(app)

    class Body(BaseModel):
        qty: int

    @app.get("/me-org")
    def me_org(org_id: OrgId) -> dict:
        return {"orgId": org_id}

    @app.get("/approver-only", dependencies=[Depends(require_role(Role.APPROVER.value))])
    def approver_only() -> dict:
        return {"ok": True}

    @app.get("/any-user")
    def any_user(user=Depends(current_user)) -> dict:
        return {"role": user.role}

    @app.get("/listing")
    def listing(params: PageParams = Depends(page_params)) -> dict:
        return {"page": params.page, "pageSize": params.page_size, "offset": params.offset}

    @app.post("/echo")
    def echo(body: Body) -> dict:
        return {"qty": body.qty}

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(_guarded_app())


def _auth(role: str, org: int = 1, level: str | None = None) -> dict:
    token = create_access_token(
        user_id=1, organization_id=org, role=role, approver_level=level, email="u@x.example"
    )
    return {"Authorization": f"Bearer {token}"}


# ---- authentication ----


def test_missing_token_is_401(client):
    r = client.get("/any-user")
    assert r.status_code == 401
    assert r.json()["code"] == "unauthenticated"


def test_invalid_token_is_401(client):
    r = client.get("/any-user", headers={"Authorization": "Bearer not.a.jwt"})
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_token"


def test_valid_token_resolves_user(client):
    r = client.get("/any-user", headers=_auth(Role.BUYER.value))
    assert r.status_code == 200
    assert r.json()["role"] == Role.BUYER.value


# ---- role guard ----


def test_role_guard_allows_matching_role(client):
    r = client.get("/approver-only", headers=_auth(Role.APPROVER.value))
    assert r.status_code == 200


def test_role_guard_blocks_other_role(client):
    r = client.get("/approver-only", headers=_auth(Role.BUYER.value))
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


# ---- company filter ----


def test_company_filter_returns_token_org(client):
    r = client.get("/me-org", headers=_auth(Role.BUYER.value, org=42))
    assert r.status_code == 200
    assert r.json()["orgId"] == 42


# ---- error shape + request id ----


def test_error_shape_has_request_id(client):
    r = client.get("/any-user")
    body = r.json()
    assert set(body) == {"code", "message", "field_errors", "request_id"}
    assert r.headers[REQUEST_ID_HEADER] == body["request_id"]


def test_request_id_echoed_from_client(client):
    rid = "my-trace-123"
    r = client.get("/any-user", headers={REQUEST_ID_HEADER: rid})
    assert r.headers[REQUEST_ID_HEADER] == rid
    assert r.json()["request_id"] == rid


def test_validation_error_shape(client):
    r = client.post("/echo", json={"qty": "not-an-int"}, headers=_auth(Role.BUYER.value))
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error"
    assert any(fe["field"] == "qty" for fe in body["field_errors"])


# ---- pagination ----


def test_pagination_defaults(client):
    r = client.get("/listing")
    assert r.json() == {"page": 1, "pageSize": 20, "offset": 0}


def test_pagination_offset_math():
    assert PageParams(page=3, page_size=20).offset == 40


@pytest.mark.parametrize("qs", ["page=0", "page_size=0", "page_size=101", "page=-1"])
def test_pagination_bounds_rejected(client, qs):
    r = client.get(f"/listing?{qs}")
    assert r.status_code == 422


# ============================== login route (credential check stubbed) ========================


class _FakeUser:
    id = 5
    name = "Rohan Mehta"
    email = "rohan.mehta@meridian-ind.example"
    role = Role.BUYER.value
    approver_level = None
    organization_id = 1


def _override_db():
    yield None  # authenticate is stubbed below, so the session is never used


@pytest.fixture
def main_client(monkeypatch) -> TestClient:
    from app.core.db import get_db

    main_app.dependency_overrides[get_db] = _override_db
    yield TestClient(main_app)
    main_app.dependency_overrides.clear()


def test_login_success_issues_token(main_client, monkeypatch):
    monkeypatch.setattr(auth_router_module, "authenticate", lambda db, email, pw: _FakeUser())
    r = main_client.post(
        "/api/v1/auth/login",
        json={"email": "rohan.mehta@meridian-ind.example", "password": "Demo@1234"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["tokenType"] == "bearer"
    assert body["user"]["email"] == "rohan.mehta@meridian-ind.example"
    # The issued token must round-trip and carry the user's org + role.
    claims = decode_token(body["accessToken"])
    assert claims["org"] == 1
    assert claims["role"] == Role.BUYER.value


def test_login_bad_credentials_is_401(main_client, monkeypatch):
    monkeypatch.setattr(auth_router_module, "authenticate", lambda db, email, pw: None)
    r = main_client.post(
        "/api/v1/auth/login", json={"email": "x@y.example", "password": "nope"}
    )
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"


def test_me_is_stateless(main_client):
    r = main_client.get("/api/v1/auth/me", headers=_auth(Role.FINANCE.value, org=9))
    assert r.status_code == 200
    assert r.json()["organizationId"] == 9
    assert r.json()["role"] == Role.FINANCE.value
