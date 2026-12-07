"""Application settings.

Values come from environment variables (or a local ``.env`` file). Defaults are safe for offline
development: ``LLM_PROVIDER=mock`` means no API key is needed and the app runs without a model.
"""

from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "ProcureHub API"
    app_version: str = "0.1.0"
    environment: str = "development"

    # AI provider
    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_model: str = "mock-model"
    llm_base_url: str = ""  # OpenAI-compatible base URL for a real provider (unused when mock)
    llm_timeout_seconds: float = 20.0
    embedding_model: str = "mock-embedding"
    ai_enabled: bool = True
    ai_rate_limit_per_minute: int = 30  # per-user cap on AI endpoints

    # Tax — single authoritative GST rate (brief: 18%). Budget checks use value EXCLUDING GST.
    # Stored as a Decimal so it never touches float; override via env GST_RATE if the brief changes.
    gst_rate: Decimal = Decimal("0.18")

    # Database
    database_url: str = "postgresql+psycopg://procurehub:procurehub@localhost:5433/procurehub"

    # RAG / embeddings — dimensionality of the vector column (MockEmbedder matches this).
    embedding_dim: int = 1536

    # Auth
    jwt_secret: str = "dev-only-change-me-use-a-32B+-random-secret-in-prod"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60

    # CORS — restricted to the local frontend by default.
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read once per process)."""
    return Settings()


settings = get_settings()
