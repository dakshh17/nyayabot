import json
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Project Info
    PROJECT_NAME: str = "NyayaBot Legal Engine"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Google Gemini Models
    GEMINI_API_KEY: str = ""
    GEMINI_REASONING_MODEL: str = "gemini-1.5-pro"
    GEMINI_FLASH_MODEL: str = "gemini-1.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    EMBEDDING_DIMENSIONS: int = 768

    # OpenRouter Models
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_REASONING_MODEL: str = "nvidia/nemotron-3.5-lightning:free"
    OPENROUTER_FLASH_MODEL: str = "nvidia/nemotron-3.5-lightning:free"
    OPENROUTER_FALLBACK_MODEL: str = "nvidia/nemotron-3.5-super-vl:free"

    # Standalone / Testing Mode (skip PostgreSQL + pgvector retrieval, run LLM pipeline only)
    DISABLE_DB: bool = False

    # Database Settings
    POSTGRES_USER: str = "nyaya_user"
    POSTGRES_PASSWORD: str = "nyaya_secure_pass"
    POSTGRES_DB: str = "nyayadocs"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = "postgresql+asyncpg://nyaya_user:nyaya_secure_pass@localhost:5432/nyayadocs"

    # Redis Settings
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_URL: str = "redis://localhost:6379/0"

    # CORS Settings
    CORS_ORIGINS: Union[List[str], str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, str) and v.startswith("["):
            return json.loads(v)
        return v

    # Retrieval & Guardrail Parameters
    RETRIEVAL_TOP_K: int = 15
    RERANK_TOP_N: int = 5
    CONFIDENCE_THRESHOLD: float = 0.35
    RRF_K: int = 60

    # Retroactivity Cutoff Date for Criminal Law Split (BNS vs IPC)
    # Incidents prior to July 1, 2024 are tried under IPC 1860 / CrPC 1973
    # Incidents on or after July 1, 2024 are tried under BNS 2023 / BNSS 2023
    RETROACTIVITY_CUTOFF_DATE: str = "2024-07-01"


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
