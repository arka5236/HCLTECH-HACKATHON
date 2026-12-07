"""Application settings.

Values come from environment variables (or a local ``.env`` file). Defaults are safe for offline
development: ``LLM_PROVIDER=mock`` means no API key is needed and the app runs without a model.
"""

from decimal import Decimal
from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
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
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("LLM_API_KEY", "GROQ_API_KEY"),
    )
    llm_model: str = "mock-model"
    llm_base_url: str = Field(
        default="",
        validation_alias=AliasChoices("LLM_BASE_URL", "GROQ_BASE_URL"),
    )
    llm_timeout_seconds: float = 20.0
    embedding_provider: str = "mock"
    embedding_model: str = "mock-embedding"
    ai_enabled: bool = True
    ai_rate_limit_per_minute: int = 30  # per-user cap on AI endpoints

    # Tax — single authoritative GST rate (brief: 18%). Budget checks use value EXCLUDING GST.
    # Stored as a Decimal so it never touches float; override via env GST_RATE if the brief changes.
    gst_rate: Decimal = Field(
        default=Decimal("0.18"),
        validation_alias=AliasChoices("GST_RATE", "DEFAULT_GST_RATE"),
    )

    # Database
    database_url: str = "postgresql+psycopg://procurehub:procurehub@localhost:5433/procurehub"

    # Embedding output dimension may differ from the fixed 1536-dimensional DB vector column.
    embedding_dim: int = 1536
    embedding_storage_dim: int = 1536

    # Auth
    jwt_secret: str = Field(
        default="dev-only-change-me-use-a-32B+-random-secret-in-prod",
        validation_alias=AliasChoices("JWT_SECRET", "JWT_SECRET_KEY"),
    )
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = Field(
        default=60,
        validation_alias=AliasChoices("JWT_EXPIRY_MINUTES", "JWT_EXPIRE_MINUTES"),
    )

    # CORS — restricted to the local frontend by default.
    cors_origins: list[str] = ["http://localhost:5173"]

    @field_validator("database_url", mode="before")
    @classmethod
    def use_sync_postgres_driver(cls, value: str) -> str:
        """The application uses synchronous SQLAlchemy sessions, not asyncpg."""
        if isinstance(value, str) and value.startswith("postgresql+asyncpg://"):
            return value.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read once per process)."""
    return Settings()


settings = get_settings()
