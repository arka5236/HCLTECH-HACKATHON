"""Per-user sliding-window rate limit for the AI endpoints.

In-process (per worker) — adequate for the demo; a multi-worker deployment would move this to Redis
(noted in SCALING). Exceeding the limit raises a 429 ``AppError`` in the standard error shape.
"""

import time
from collections import defaultdict, deque

from app.core.config import settings
from app.core.errors import AppError

_WINDOW_SECONDS = 60.0
_calls: dict[int, deque[float]] = defaultdict(deque)


def check_rate_limit(user_id: int, limit: int | None = None) -> None:
    """Record a call for ``user_id``; raise 429 if more than ``limit`` in the last minute."""
    cap = settings.ai_rate_limit_per_minute if limit is None else limit
    now = time.monotonic()
    q = _calls[user_id]
    while q and q[0] <= now - _WINDOW_SECONDS:
        q.popleft()
    if len(q) >= cap:
        raise AppError(
            "rate_limited",
            f"Too many AI requests; limit is {cap} per minute. Please wait and retry.",
            status_code=429,
        )
    q.append(now)


def reset() -> None:
    """Clear all counters (used by tests)."""
    _calls.clear()
