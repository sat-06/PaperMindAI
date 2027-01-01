"""Application configuration powered by pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_async_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL and SQLite connection strings for async SQLAlchemy."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    elif url.startswith("sqlite:///") and not url.startswith("sqlite+aiosqlite:///"):
        url = "sqlite+aiosqlite:///" + url[len("sqlite:///") :]

    if url.startswith("postgresql+asyncpg://"):
        parsed = urlparse(url)
        query_items = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if "sslmode" in query_items:
            ssl_mode = query_items.pop("sslmode")
            if ssl_mode in {"require", "verify-ca", "verify-full"} and "ssl" not in query_items:
                query_items["ssl"] = "require"
        # asyncpg does not accept channel_binding in URL params
        query_items.pop("channel_binding", None)
        new_query = urlencode(query_items)
        url = urlunparse(parsed._replace(query=new_query))
    return url


class Settings(BaseSettings):
    """Typed environment settings with low-memory defaults for Render Free."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "PaperMindAI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./indicresearchmind_dev.db"

    # Sarvam AI
    SARVAM_API_KEY: str = ""
    SARVAM_CHAT_MODEL: str = "sarvam-105b"
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TRANSLATE_MODEL: str = "mayura:v1"
    SARVAM_TIMEOUT_SECONDS: int = 60

    # JWT Authentication
    JWT_SECRET: str = "dev-insecure-change-me-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # CORS
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    # Local Filesystem Storage
    UPLOAD_DIR: str = ""

    # Embeddings & Vector Search
    USE_ONNX: bool = True
    EMBEDDING_PROVIDER: Literal["onnx", "remote"] = "onnx"
    EMBEDDING_MODEL_DIR: str = "./models/all-MiniLM-L6-v2-onnx"
    EMBEDDING_DIM: int = 384
    EMBEDDING_BATCH_SIZE: int = Field(default=8, ge=1, le=32)
    EMBEDDING_MAX_LENGTH: int = Field(default=256, ge=64, le=512)
    REMOTE_EMBEDDING_URL: str = ""
    REMOTE_EMBEDDING_API_KEY: str = ""
    VECTOR_ADD_BATCH_SIZE: int = Field(default=32, ge=8, le=128)
    FAISS_CACHE_MAX_USERS: int = Field(default=5, ge=1, le=20)
    HYBRID_SEARCH_ENABLED: bool = True
    HYBRID_CANDIDATES: int = Field(default=50, ge=10, le=200)
    HYBRID_RRF_K: int = Field(default=60, ge=1, le=1000)

    # Render Free Concurrency & Memory Guardrails
    MAX_CONCURRENT_PROCESSING: int = Field(default=1, ge=1, le=4)
    MAX_DOCUMENT_SIZE_MB: int = Field(default=15, ge=1, le=50)
    MAX_PDF_PAGES: int = Field(default=80, ge=1, le=250)
    MAX_OCR_PAGES: int = Field(default=10, ge=1, le=20)
    MEMORY_LIMIT_MB: int = Field(default=512, ge=128, le=8192)
    MEMORY_SOFT_LIMIT_MB: int = Field(default=420, ge=100, le=8192)
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=60, ge=10, le=600)

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_db(cls, value: str) -> str:
        return normalize_async_database_url(value)

    @model_validator(mode="after")
    def _validate_production_security(self) -> Settings:
        if self.ENVIRONMENT in {"production", "staging"}:
            if (
                self.JWT_SECRET == "dev-insecure-change-me-in-production-32bytes"
                or len(self.JWT_SECRET.strip()) < 32
            ):
                raise ValueError(
                    "JWT_SECRET must be set to a strong secret (>= 32 characters) in production/staging."
                )
        return self

    @property
    def async_database_url(self) -> str:
        return normalize_async_database_url(self.DATABASE_URL)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.FRONTEND_ORIGIN.split(",") if o.strip()]

    @property
    def max_document_size_bytes(self) -> int:
        return self.MAX_DOCUMENT_SIZE_MB * 1024 * 1024

    @property
    def resolved_upload_dir(self) -> Path:
        """Resolve UPLOAD_DIR to an absolute path, defaulting to backend/uploads/."""
        backend_dir = Path(__file__).resolve().parents[2]
        raw = self.UPLOAD_DIR.strip()
        if not raw:
            return (backend_dir / "uploads").resolve()
        candidate = Path(raw)
        if candidate.is_absolute():
            return candidate.resolve()
        # Handle "backend/uploads" cleanly when running from either repo root or backend/
        if raw.replace("\\", "/").startswith("backend/"):
            repo_root = backend_dir.parent
            return (repo_root / candidate).resolve()
        return (backend_dir / candidate).resolve()

    @property
    def resolved_embedding_model_dir(self) -> Path:
        """Resolve EMBEDDING_MODEL_DIR relative to backend/ when not absolute."""
        backend_dir = Path(__file__).resolve().parents[2]
        raw = self.EMBEDDING_MODEL_DIR.strip()
        candidate = Path(raw)
        if candidate.is_absolute():
            return candidate.resolve()
        if raw.replace("\\", "/").startswith("backend/"):
            repo_root = backend_dir.parent
            return (repo_root / candidate).resolve()
        return (backend_dir / candidate).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
