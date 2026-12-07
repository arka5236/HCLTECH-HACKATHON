"""FastAPI application entrypoint.

Phase 0 wires up the app, CORS and a single health endpoint. Routers for auth, catalogue,
requisitions, AI, etc. are added in later phases. All routes live under the ``/api/v1`` prefix.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health", tags=["health"])
def health() -> dict:
    """Liveness probe. Confirms the API is up without touching the database or any model."""
    return {
        "status": "ok",
        "service": "procurehub-api",
        "version": settings.app_version,
        "aiEnabled": settings.ai_enabled,
    }
