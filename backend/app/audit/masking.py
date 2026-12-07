"""PII masking for logs and audit before/after JSON.

GSTIN, PAN, email and mobile are masked wherever they appear, so the append-only audit trail and
logs never store them in the clear. Masking keeps enough of each value to be recognisable for
support (first/last chars) while hiding the middle. ``mask_pii`` walks dicts/lists recursively and
masks by key name; ``password_hash`` and similar secrets are dropped entirely.
"""

import re
from typing import Any

_SECRET_KEYS = {"password", "password_hash", "token", "access_token", "secret"}
_EMAIL_KEYS = {"email"}
_MOBILE_KEYS = {"mobile", "phone"}
_GSTIN_KEYS = {"gstin"}
_PAN_KEYS = {"pan"}


def mask_email(value: str) -> str:
    """``rohan.mehta@meridian-ind.example`` -> ``r***a@m***e``."""
    if "@" not in value:
        return mask_generic(value)
    local, _, domain = value.partition("@")
    return f"{_edge(local)}@{_edge(domain)}"


def mask_gstin(value: str) -> str:
    """Keep the 2-digit state code and last 2 chars; mask the 11 in the middle (incl. the PAN)."""
    if len(value) != 15:
        return mask_generic(value)
    return f"{value[:2]}{'*' * 11}{value[-2:]}"


def mask_pan(value: str) -> str:
    if len(value) != 10:
        return mask_generic(value)
    return f"{value[:2]}*****{value[-1]}"


def mask_mobile(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) < 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_generic(value: str) -> str:
    if len(value) <= 2:
        return "*" * len(value)
    return _edge(value)


def _edge(value: str) -> str:
    """First and last char kept, middle starred (min 1 star)."""
    if len(value) <= 2:
        return "*" * len(value)
    return f"{value[0]}{'*' * (len(value) - 2)}{value[-1]}"


def _mask_by_key(key: str, value: Any) -> Any:
    k = key.lower()
    if k in _SECRET_KEYS:
        return "***"
    if not isinstance(value, str):
        return value
    if k in _EMAIL_KEYS:
        return mask_email(value)
    if k in _GSTIN_KEYS:
        return mask_gstin(value)
    if k in _PAN_KEYS:
        return mask_pan(value)
    if k in _MOBILE_KEYS:
        return mask_mobile(value)
    return value


def mask_pii(obj: Any) -> Any:
    """Return a copy of ``obj`` with PII masked by key name (recurses dicts and lists)."""
    if isinstance(obj, dict):
        return {k: mask_pii(_mask_by_key(k, v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask_pii(item) for item in obj]
    return obj


# Free-text masking (e.g. an AI question), by pattern rather than key name.
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_GSTIN_RE = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_MOBILE_RE = re.compile(r"\b[6-9][0-9]{9}\b")


def mask_text(text: str) -> str:
    """Mask GSTIN, PAN, email and Indian mobile numbers inside free text (GSTIN before PAN)."""
    text = _GSTIN_RE.sub(lambda m: mask_gstin(m.group(0)), text)
    text = _PAN_RE.sub(lambda m: mask_pan(m.group(0)), text)
    text = _EMAIL_RE.sub(lambda m: mask_email(m.group(0)), text)
    text = _MOBILE_RE.sub(lambda m: mask_mobile(m.group(0)), text)
    return text
