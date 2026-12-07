"""AI-A (buying assistant) request/response models — camelCase per brief §2.9.

Every money field is computed by code; the LLM contributes only ``intent``, the extracted needs,
and each item's one-line ``reason``.
"""

from app.core.schemas import CamelModel, Money


class AssistantRequest(CamelModel):
    query: str
    cost_center_id: int | None = None


class AssistantItem(CamelModel):
    sku: str
    name: str
    quantity: int
    unit_price: Money
    line_total: Money
    reason: str


class NoMatch(CamelModel):
    query: str
    sku: str | None = None
    name: str | None = None
    unit_price: Money | None = None
    reason: str


class AssistantResponse(CamelModel):
    intent: str
    items: list[AssistantItem] = []
    not_matched: list[NoMatch] = []
    order_subtotal: Money
    gst: Money
    order_total: Money
    budget: Money | None = None
    within_budget: bool = True
    amount_under_over: Money | None = None  # positive = under budget
    clarification: str | None = None
    message: str
    fallback: bool = False


# --- AI-B policy RAG ---

class PolicyRequest(CamelModel):
    question: str


class PolicySource(CamelModel):
    document: str
    section: str | None = None
    version: str


class PolicyResponse(CamelModel):
    answer: str
    confidence: str  # HIGH / MEDIUM / LOW
    sources: list[PolicySource] = []
    follow_up_required: bool = False
