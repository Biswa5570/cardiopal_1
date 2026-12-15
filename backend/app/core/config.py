from __future__ import annotations

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CardioPal"
    APP_ENV: str = "development"
    SIMULATION_MODE: bool = True
    SECRET_KEY: str = "cardiopal-dev-secret-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite:///./cardiopal.db"
    USE_SQLITE_FALLBACK: bool = True
    REDIS_URL: str = ""

    LLM_PROVIDER: str = "openai"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_TIMEOUT_SECONDS: int = 25

    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_PROJECT: str = "cardiopal"
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"

    AUTO_SIMULATION_ENABLED: bool = False
    SIMULATION_INTERVAL_SECONDS: int = 15

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def has_openai_key(self) -> bool:
        key = (self.OPENAI_API_KEY or "").strip()
        return bool(key) and not key.startswith("your-") and key != "sk-..."

    @property
    def ai_mode_label(self) -> str:
        return "OpenAI Live Mode" if self.has_openai_key else "Demo AI Mode (Deterministic Fallback)"


@lru_cache
def get_settings() -> Settings:
    return Settings()
