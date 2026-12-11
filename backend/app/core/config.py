"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings(BaseModel):
    APP_NAME: str = "AI OPS"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'ai_ops.db').as_posix()}",
    )

    # Redis (optional for local dev)
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    # Auth & Security
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY", "ai-ops-dev-secret-change-in-production-9f8a7b6c"
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
    )

    # CORS
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        ).split(",")
        if o.strip()
    ]

    # LLM Provider Configuration
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", os.getenv("LLM_PROVIDER", "gemini"))
    AI_FALLBACK_PROVIDER: str = os.getenv("AI_FALLBACK_PROVIDER", "local_evidence_engine")
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", os.getenv("AI_PROVIDER", "gemini"))
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_TIMEOUT_SECONDS: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20.0"))
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Optional External Integrations (server-side defaults)
    GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")
    PROMETHEUS_URL: str = os.getenv("PROMETHEUS_URL", "")
    LOKI_URL: str = os.getenv("LOKI_URL", "")

    # Judge Demo Mode
    DEMO_MODE_ENABLED: bool = os.getenv("DEMO_MODE_ENABLED", "true").lower() == "true"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
