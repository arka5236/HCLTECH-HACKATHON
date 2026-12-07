"""Phase 5 — AI-A buying assistant (acceptance §13, §14, §15, §19).

Uses the deterministic MockLlm (LLM_PROVIDER=mock). Numbers are checked against the brief; they
come from the rules engine, not the model.
"""

from app.ai.graph import run_assistant
from app.ai.llm import MockLlm
from tests.conftest import login, requires_db

pytestmark = requires_db

ROHAN = "rohan.mehta@meridian-ind.example"
ANAND = "anand.kulkarni@zenith-tex.example"


# ---- §13: 20-seat Pune centre within a ₹16 lakh budget ----


def test_20_seat_centre_within_budget(api, db):
    headers, _, _ = login(api, ROHAN)
    r = api.post("/api/v1/ai/assistant",
                 json={"query": "Set up a 20-seat Pune centre with a budget of ₹16 lakh"},
                 headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["intent"] == "BUYING"
    assert len(body["items"]) == 4
    assert body["orderSubtotal"] == "1506000.00"
    assert body["withinBudget"] is True
    assert body["amountUnderOver"] == "94000.00"
    # Every item carries a one-line reason and a code-computed price.
    assert all(item["reason"] for item in body["items"])
    skus = {item["sku"] for item in body["items"]}
    assert skus == {"VL-14", "CV-24", "DK-C1", "EL-T2"}


# ---- §14: headsets under ₹3,000 → above limit, no match ----


def test_headsets_under_limit_no_match(api, db):
    headers, _, _ = login(api, ROHAN)
    r = api.post("/api/v1/ai/assistant",
                 json={"query": "I need 20 headsets under ₹3,000"}, headers=headers)
    body = r.json()
    assert body["items"] == []
    assert len(body["notMatched"]) == 1
    nm = body["notMatched"][0]
    assert nm["sku"] == "HS-H200"
    assert nm["unitPrice"] == "3450.00"
    assert "limit" in nm["reason"].lower()


# ---- §15: order paper, no quantity → clarifying question ----


def test_order_paper_asks_clarification(api, db):
    headers, _, _ = login(api, ROHAN)
    r = api.post("/api/v1/ai/assistant",
                 json={"query": "Please order paper for the Pune office"}, headers=headers)
    body = r.json()
    assert body["clarification"] is not None
    assert "how many" in body["clarification"].lower()
    assert body["items"] == []


# ---- isolation: the assistant prices from the caller's own contract ----


def test_assistant_prices_are_company_scoped(api, db):
    headers, _, _ = login(api, ANAND)
    r = api.post("/api/v1/ai/assistant",
                 json={"query": "20 laptops"}, headers=headers)
    body = r.json()
    laptop = next(i for i in body["items"] if i["sku"] == "VL-14")
    assert laptop["unitPrice"] == "53900.00"  # Zenith tier, not Meridian's 52,700


# ---- §19: AI disabled → fallback still serves the core app ----


def test_disabled_ai_falls_back(api, db, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ai_enabled", False)
    headers, _, _ = login(api, ROHAN)
    r = api.post("/api/v1/ai/assistant",
                 json={"query": "laptop"}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["fallback"] is True
    assert any(i["sku"] == "VL-14" for i in body["items"])


# ---- graph unit: routing + numbers come from code ----


def test_graph_routes_policy_to_handoff(db):
    state = run_assistant(db, MockLlm(), org_id=1, query="who approves a ₹15 lakh order?")
    assert state["intent"] == "POLICY"
    assert state["items"] == []
