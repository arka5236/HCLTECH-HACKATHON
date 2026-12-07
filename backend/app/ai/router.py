"""AI-A assistant endpoint.

Runs the LangGraph pipeline. If AI is disabled (``AI_ENABLED=false``) or the model fails, it falls
back to a plain catalogue search so the core journey keeps working (brief failure behaviour).
"""

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.graph import _org_tiers, run_assistant
from app.ai.llm import LlmError, get_llm
from app.ai.schemas import AssistantItem, AssistantRequest, AssistantResponse, NoMatch
from app.auth.deps import CurrentUser
from app.catalogue.models import Product
from app.core.config import settings
from app.core.db import get_db
from app.rules.money import to_money
from app.rules.tier_pricing import unit_price

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])

DbSession = Annotated[Session, Depends(get_db)]

ZERO = Decimal("0.00")


def _build_response(state) -> AssistantResponse:
    intent = state.get("intent", "BUYING")
    clar = state.get("clarification")
    if clar:
        return AssistantResponse(
            intent=intent, order_subtotal=ZERO, gst=ZERO, order_total=ZERO,
            clarification=clar, message=clar,
        )

    items = [AssistantItem(**i) for i in state.get("items", [])]
    not_matched = [NoMatch(**n) for n in state.get("not_matched", [])]
    subtotal = state.get("subtotal", ZERO)
    budget = state.get("budget")
    within = state.get("within_budget", True)
    under_over = state.get("amount_under_over")

    if intent != "BUYING":
        msg = ("This looks like a policy question — please use the policy assistant for that."
               if intent == "POLICY"
               else "This looks like an agent task, which isn't available here.")
    elif items:
        msg = f"{len(items)} item(s) ready to order; subtotal ₹{subtotal}."
        if budget is not None:
            msg += (f" Within budget by ₹{under_over}." if within
                    else f" Over budget by ₹{-under_over}.")
    elif not_matched:
        msg = "Nothing could be ordered as requested. " + " ".join(n.reason for n in not_matched)
    else:
        msg = "No matching catalogue items were found."

    return AssistantResponse(
        intent=intent, items=items, not_matched=not_matched,
        order_subtotal=subtotal, gst=state.get("gst", ZERO), order_total=state.get("total", ZERO),
        budget=budget, within_budget=within, amount_under_over=under_over, message=msg,
    )


def _fallback(db: Session, org_id: int, query: str, why: str) -> AssistantResponse:
    """Plain catalogue search (no LLM): match on-contract products by query tokens."""
    tiers = _org_tiers(db, org_id, date.today())
    products = db.query(Product).filter(Product.sku.in_(tiers.keys())).all()
    tokens = [t for t in query.lower().split() if len(t) > 2]
    items: list[AssistantItem] = []
    for p in products:
        hay = f"{p.name} {p.category or ''} {p.sku}".lower()
        if any(tok in hay for tok in tokens):
            price = unit_price(tiers[p.sku], 1)
            items.append(AssistantItem(
                sku=p.sku, name=p.name, quantity=1, unit_price=price,
                line_total=to_money(price), reason="Catalogue match (AI unavailable).",
            ))
    subtotal = to_money(sum((i.line_total for i in items), ZERO))
    return AssistantResponse(
        intent="BUYING", items=items, order_subtotal=subtotal, gst=ZERO, order_total=subtotal,
        message=f"AI assistant fallback ({why}); showing catalogue matches.", fallback=True,
    )


@router.post("/assistant", response_model=AssistantResponse)
def assistant(body: AssistantRequest, user: CurrentUser, db: DbSession) -> AssistantResponse:
    """Natural-language buying assistant. Numbers are computed by code, not the model."""
    if not settings.ai_enabled:
        return _fallback(db, user.organization_id, body.query, "AI is turned off")
    try:
        state = run_assistant(db, get_llm(), user.organization_id, body.query)
    except LlmError:
        return _fallback(db, user.organization_id, body.query, "the model is unavailable")
    return _build_response(state)
