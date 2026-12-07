"""Request-ID middleware and access logging.

Every request gets an ``X-Request-ID`` (taken from the inbound header if the client sent one,
else generated). It is stored on ``request.state`` and in a context variable so error responses,
logs and (Phase 4) audit rows can all reference the same id — one id ties together every step of
one action. The id is echoed back in the response header.
"""

import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.types import ASGIApp

REQUEST_ID_HEADER = "X-Request-ID"
request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

logger = logging.getLogger("procurehub.access")


def current_request_id() -> str | None:
    """The current request's id, usable outside the request object (e.g. in audit code)."""
    return request_id_ctx.get()


class RequestIDMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        request.state.request_id = request_id
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers[REQUEST_ID_HEADER] = request_id
        # Path/method/status only — no query string or body, to avoid logging PII.
        logger.info(
            "%s %s -> %s (%.1fms) rid=%s",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response
