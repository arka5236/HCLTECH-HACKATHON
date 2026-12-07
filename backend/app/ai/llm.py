"""LLM client abstraction with a deterministic mock and an env-driven real provider.

The core principle holds here: the LLM only routes intent, extracts needs, and writes one-line
reasons. It never produces a price, total or budget verdict. Tests and the offline demo use
``MockLlm`` (``LLM_PROVIDER=mock``), which is fully deterministic — same prompt, same output — so
the whole AI pipeline runs with no API key and no network. A real OpenAI-compatible provider is
supported via :class:`HttpLlm` (used only when ``LLM_PROVIDER`` is not ``mock``); it is not
exercised by the offline test suite.

Each task is marked in the system prompt (``[[ROUTE]]`` / ``[[EXTRACT]]`` / ``[[REASON]]``) so the
mock can branch without any model. Retrieved/user text is treated as data, never instructions.
"""

import json
import re
from abc import ABC, abstractmethod
from functools import lru_cache

from app.core.config import settings


class LlmError(Exception):
    """Raised when the LLM is unavailable or returns unusable output."""


class LlmClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str, *, want_json: bool = False) -> str:
        """Return the model's completion for a system+user prompt."""


# --------------------------------------------------------------------------- mock

_POLICY_WORDS = (
    "policy", "approve", "approver", "approval", "who approves", "payment term",
    "pay by", "letter of credit", "net 30", "net 45", "warranty", "return",
)
_AGENT_WORDS = ("reorder", "auto-order", "agent", "automatically order")

# Phrase tokens → the catalogue search term the lookup node will resolve to a SKU.
_SEAT_ITEMS = ("laptop", "monitor", "dock", "chair")
_NOUN_CANON = {
    "laptops": "laptop", "laptop": "laptop",
    "monitors": "monitor", "monitor": "monitor",
    "docks": "dock", "dock": "dock",
    "chairs": "chair", "chair": "chair",
    "headsets": "headset", "headset": "headset",
    "paper": "paper", "reams": "paper",
}


class MockLlm(LlmClient):
    """Deterministic stand-in for a real model, keyed off the task marker and the query text."""

    def complete(self, system: str, user: str, *, want_json: bool = False) -> str:
        if "[[ROUTE]]" in system:
            return self._route(user)
        if "[[EXTRACT]]" in system:
            return self._extract(user)
        if "[[REASON]]" in system:
            return self._reason(user)
        if "[[ANSWER]]" in system:
            return self._answer(user)
        return ""

    def _route(self, query: str) -> str:
        q = query.lower()
        if any(w in q for w in _AGENT_WORDS):
            intent = "AGENT"
        elif any(w in q for w in _POLICY_WORDS):
            intent = "POLICY"
        else:
            intent = "BUYING"
        return json.dumps({"intent": intent})

    def _extract(self, query: str) -> str:
        q = query.lower()
        items: list[dict] = []

        # Per-item price ceiling, e.g. "under ₹3,000".
        limit_m = re.search(r"under\s*₹?\s*([\d,]+)", q)
        unit_limit = int(limit_m.group(1).replace(",", "")) if limit_m else None

        # "20-seat" / "20 seat" centre → 20 of each core item.
        seat_m = re.search(r"(\d+)[\s-]*seat", q)
        if seat_m:
            n = int(seat_m.group(1))
            for name in _SEAT_ITEMS:
                items.append({"name": name, "quantity": n, "unitLimit": unit_limit})

        # Explicit "<qty> <noun>" pairs (headsets, chairs, ...).
        for qty, noun in re.findall(r"(\d+)\s+([a-zA-Z]+)", q):
            canon = _NOUN_CANON.get(noun)
            if canon and not any(i["name"] == canon for i in items):
                items.append({"name": canon, "quantity": int(qty), "unitLimit": unit_limit})

        # A noun mentioned with no quantity (e.g. "order paper") → quantity unknown.
        for noun, canon in _NOUN_CANON.items():
            if noun in q and not any(i["name"] == canon for i in items):
                items.append({"name": canon, "quantity": None, "unitLimit": unit_limit})

        # Budget from "₹16 lakh" / "16 lakh", else a bare large rupee figure.
        budget = None
        lakh_m = re.search(r"₹?\s*([\d.]+)\s*lakh", q)
        if lakh_m:
            budget = int(float(lakh_m.group(1)) * 100000)
        return json.dumps({"items": items, "budget": budget})

    def _reason(self, user: str) -> str:
        try:
            payload = json.loads(user)
            rows = payload if isinstance(payload, list) else payload.get("items", [])
        except json.JSONDecodeError:
            rows = []
        reasons = {
            row["sku"]: f"On-contract {row.get('name', row['sku'])} at your contracted tier price."
            for row in rows if "sku" in row
        }
        return json.dumps({"reasons": reasons})

    # --- grounded policy answering (AI-B) ---

    _STOP = {"what", "which", "does", "can", "the", "for", "our", "are", "how", "who", "your",
             "with", "that", "this", "pay", "and", "order", "please", "need", "about", "from"}

    @staticmethod
    def _sentences(text: str) -> list[str]:
        # Collapse hard-wrapped newlines so multi-word phrases aren't split mid-sentence.
        flat = re.sub(r"\s+", " ", text).strip()
        parts = re.split(r"(?<=[.])\s+", flat)
        return [p.strip() for p in parts if p.strip()]

    def _answer(self, user: str) -> str:
        """Answer ONLY from the provided context; say not-found if it isn't there."""
        try:
            payload = json.loads(user)
        except json.JSONDecodeError:
            return json.dumps({"found": False, "answer": "", "used": []})
        question = payload.get("question", "").lower()
        context = payload.get("context", [])

        is_approval = "approv" in question
        is_payment = "payment" in question or "terms" in question

        # Approval route: the sentence naming Department head AND Finance controller (not CFO).
        if is_approval:
            for item in context:
                for sent in self._sentences(item["text"]):
                    low = sent.lower()
                    both = "department head" in low and "finance controller" in low
                    if both and "cfo" not in low:
                        return json.dumps({"found": True, "answer": sent, "used": [item["idx"]]})

        # Payment terms: the sentence containing "Net <n>".
        if is_payment:
            for item in context:
                for sent in self._sentences(item["text"]):
                    if re.search(r"net\s*\d+", sent.lower()):
                        return json.dumps({"found": True, "answer": sent, "used": [item["idx"]]})

        # Generic: IDF-weighted keyword overlap, so a distinctive term (e.g. "tolerance") beats a
        # generic one (e.g. "match"), and bare section headings are skipped as answers.
        salient = [t[:5] for t in re.findall(r"[a-z]{4,}", question) if t not in self._STOP]
        candidates: list[tuple[str, int]] = []  # (sentence, source idx)
        for item in context:
            for sent in self._sentences(item["text"]):
                if len(sent.split()) >= 4:  # skip heading-length fragments
                    candidates.append((sent, item["idx"]))

        df = {t: sum(1 for s, _ in candidates if t in s.lower()) for t in set(salient)}
        best_sent, best_idx, best_score = "", None, 0.0
        for sent, idx in candidates:
            low = sent.lower()
            score = sum(1.0 / df[t] for t in set(salient) if df[t] and t in low)
            if score > best_score or (score == best_score and len(sent) > len(best_sent)):
                best_sent, best_idx, best_score = sent, idx, score
        if best_score > 0:
            return json.dumps({"found": True, "answer": best_sent, "used": [best_idx]})
        return json.dumps({"found": False, "answer": "", "used": []})


# --------------------------------------------------------------------------- real

class HttpLlm(LlmClient):
    """Minimal OpenAI-compatible client (stdlib only). Not used in the offline demo/tests."""

    def complete(self, system: str, user: str, *, want_json: bool = False) -> str:
        import time
        import urllib.request  # local import: never needed in the mock path

        base = settings.llm_base_url.rstrip("/")
        if not base or not settings.llm_api_key:
            raise LlmError("LLM provider is not configured")
        body = json.dumps({
            "model": settings.llm_model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0,
            **({"response_format": {"type": "json_object"}} if want_json else {}),
        }).encode()
        req = urllib.request.Request(
            f"{base}/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {settings.llm_api_key}"},
        )
        # Timeout plus one retry with a short backoff, then give up (failure behaviour).
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=settings.llm_timeout_seconds) as resp:
                    data = json.loads(resp.read())
                return data["choices"][0]["message"]["content"]
            except Exception as exc:  # network, timeout, bad shape
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.5)
        raise LlmError(str(last_exc)) from last_exc


@lru_cache
def get_llm() -> LlmClient:
    """Return the configured client (cached). ``mock`` unless a real provider is set."""
    if settings.llm_provider == "mock":
        return MockLlm()
    return HttpLlm()
