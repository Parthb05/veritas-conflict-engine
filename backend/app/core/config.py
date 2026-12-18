"""Application configuration managed via Pydantic Settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"
LOCAL_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV_PATH), str(LOCAL_ENV_PATH)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "veritas-conflict-engine"
    app_env: str = "development"
    log_level: str = "INFO"
    backend_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    database_url: str = (
        "postgresql+psycopg://veritas:veritas_dev_password@localhost:5433/veritas_db"
    )

    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    embedding_dimensions: int = 384

    primary_llm_provider: str = "groq"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"

    fallback_llm_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"

    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen2.5:7b"

    hybrid_rrf_k: int = 60
    hybrid_top_k: int = 12
    claim_similarity_threshold: float = 0.58
    quote_verification_min_ratio: float = 0.90
    max_query_token_budget: int = 12000


@lru_cache
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()
