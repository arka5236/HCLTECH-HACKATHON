"""FastAPI application entrypoint.

Wires the app, CORS, the request-ID middleware, the standard error handlers and the routers.
All routes live under the ``/api/v1`` prefix; interactive docs at ``/docs``.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.middleware import REQUEST_ID_HEADER, RequestIDMiddleware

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


@app.get("/api/v1/health", tags=["health"])
def health() -> dict:
    """Liveness probe. Confirms the API is up without touching the database or any model."""
    return {
        "status": "ok",
        "service": "procurehub-api",
        "version": settings.app_version,
        "aiEnabled": settings.ai_enabled,
    }
