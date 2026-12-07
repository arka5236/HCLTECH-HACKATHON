"""Phase 6 — AI-B policy RAG (acceptance §16, §17, §18) + isolation and expiry filtering.

Uses MockEmbedder + MockLlm; the `kb` fixture ingests the knowledge base into the rolled-back
test session, so retrieval and answers are deterministic and isolated.
"""

from datetime import date

from sqlalchemy import select

from app.ai.embeddings import MockEmbedder
from app.ai.retrieve import retrieve
from app.core.enums import Role
from app.core.security import create_access_token
from app.organization.models import Organization
from tests.conftest import requires_db

pytestmark = requires_db


def _headers(org: int, role: str = Role.BUYER.value) -> dict:
    token = create_access_token(user_id=1, organization_id=org, role=role, email="u@x.example")
    return {"Authorization": f"Bearer {token}"}


def _org_id(api, email: str) -> int:
    r = api.post("/api/v1/auth/login", json={"email": email, "password": "Demo@1234"})
    return r.json()["user"]["organizationId"]


# ---- §16: who approves ₹15 lakh → Dept head then Finance controller, HIGH, v2026.2 ----


def test_who_approves_15_lakh(api, kb):
    org = _org_id(api, "rohan.mehta@meridian-ind.example")
    r = api.post("/api/v1/ai/policy",
                 json={"question": "Who approves a 15 lakh order approval?"},
                 headers=_headers(org))
    assert r.status_code == 200, r.text
    body = r.json()
    assert "Department head" in body["answer"]
    assert "Finance controller" in body["answer"]
    assert body["confidence"] == "HIGH"
    assert body["followUpRequired"] is False
    versions = {s["version"] for s in body["sources"]}
    assert "2026.2" in versions
    assert "2025.3" not in versions  # expired policy never cited


# ---- §17: letter of credit → not found + follow-up ----


def test_letter_of_credit_not_found(api, kb):
    org = _org_id(api, "rohan.mehta@meridian-ind.example")
    r = api.post("/api/v1/ai/policy",
                 json={"question": "Can we pay by letter of credit?"}, headers=_headers(org))
    body = r.json()
    assert body["followUpRequired"] is True
    assert body["sources"] == []
    assert "couldn't find" in body["answer"].lower() or "not found" in body["answer"].lower()


# ---- §18: payment terms per company ----


def test_payment_terms_meridian_net_30(api, kb):
    org = _org_id(api, "rohan.mehta@meridian-ind.example")
    r = api.post("/api/v1/ai/policy",
                 json={"question": "What are our payment terms?"}, headers=_headers(org))
    body = r.json()
    assert "Net 30" in body["answer"]
    assert body["followUpRequired"] is False


def test_payment_terms_zenith_net_45_isolated(api, kb):
    org = _org_id(api, "anand.kulkarni@zenith-tex.example")
    r = api.post("/api/v1/ai/policy",
                 json={"question": "What are our payment terms?"}, headers=_headers(org))
    body = r.json()
    assert "Net 45" in body["answer"]
    assert "Net 30" not in body["answer"]  # Meridian's terms never leak to Zenith


# ---- retrieval-level: Zenith document never a candidate for Meridian ----


def test_retrieval_isolation(db, kb):
    meridian = db.scalar(select(Organization.id).where(Organization.org_code == "MI-00418"))
    result = retrieve(db, MockEmbedder(), meridian, "payment terms", date.today())
    titles = {h.document for h in result.hits}
    assert not any("Zenith" in t for t in titles)


def test_disabled_ai_policy_returns_not_found(api, kb, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ai_enabled", False)
    org = _org_id(api, "rohan.mehta@meridian-ind.example")
    r = api.post("/api/v1/ai/policy",
                 json={"question": "What are our payment terms?"}, headers=_headers(org))
    assert r.json()["followUpRequired"] is True
