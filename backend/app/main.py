"""FastAPI application entrypoint.

Wires the app, CORS, the request-ID middleware, the standard error handlers and the routers.
All routes live under the ``/api/v1`` prefix; interactive docs at ``/docs``.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.router import router as ai_router
from app.approval.router import router as approval_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.catalogue.router import router as catalogue_router
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.middleware import REQUEST_ID_HEADER, RequestIDMiddleware
from app.invoice.router import router as invoice_router
from app.organization.router import router as registration_router
from app.purchase_order.router import router as po_router
from app.receipt.router import router as receipt_router
from app.requisition.router import router as requisition_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title=settings.app_name, version=settings.app_version)

# Request-ID is the outermost layer so every response (including error responses) carries one.
app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[REQUEST_ID_HEADER],
)

install_error_handlers(app)

app.include_router(auth_router)
app.include_router(registration_router)
app.include_router(catalogue_router)
app.include_router(requisition_router)
app.include_router(approval_router)
app.include_router(po_router)
app.include_router(receipt_router)
app.include_router(invoice_router)
app.include_router(audit_router)
app.include_router(ai_router)


@app.get("/api/v1/health", tags=["health"])
def health() -> dict:
    """Liveness probe. Confirms the API is up without touching the database or any model."""
    return {
        "status": "ok",
        "service": "procurehub-api",
        "version": settings.app_version,
        "aiEnabled": settings.ai_enabled,
    }
