"""Typed environment configuration shared by the API and voice worker."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_LIVEKIT_KEY = "devkey"
DEV_LIVEKIT_SECRET = "secret"
DEV_INTERNAL_TOKEN = "dev-internal-token-change-me"


class ConfigurationError(RuntimeError):
    """Raised when environment configuration is missing or malformed."""


class Settings(BaseSettings):
    """Runtime settings with safe local defaults.

    Values come from process environment variables, then a local ``.env`` file,
    then the defaults below. Production refuses development credentials and
    missing provider keys.
    """

    model_config = SettingsConfigDict(
        # Load the shared example-derived .env first, then let an ignored
        # .env.local override it with machine-specific values such as the key.
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["local", "test", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    database_url: str = "postgresql+asyncpg://margaret:margaret@localhost:5433/margaret"

    livekit_url: str = "ws://localhost:7880"
    livekit_public_url: str = ""
    livekit_api_key: str = DEV_LIVEKIT_KEY
    livekit_api_secret: str = DEV_LIVEKIT_SECRET
    livekit_agent_name: str = "margaret"

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    stt_model: str = "openai/gpt-transcribe"
    llm_model: str = "deepseek/deepseek-v4.1-flash-1214"
    tts_model: str = "heygen/heygen-voice-1-turbo"
    tts_voice: str = "nadine"
    tts_response_format: Literal["pcm"] = "pcm"
    tts_sample_rate: int = Field(default=44100, ge=8000, le=96000)

    api_base_url: str = "http://localhost:8000"
    internal_api_token: str = DEV_INTERNAL_TOKEN
    cors_origins: str = "http://localhost:3000"

    trainer_name: str = "your course trainer"
    trainer_contact: str = "your course handbook"

    session_ttl_minutes: int = Field(default=60, ge=5, le=1440)
    max_turn_chars: int = Field(default=2000, ge=100, le=20000)
    max_request_bytes: int = Field(default=65536, ge=1024, le=5_000_000)
    rate_limit_per_minute: int = Field(default=30, ge=1, le=1000)

    @field_validator("livekit_url", "livekit_public_url")
    @classmethod
    def _validate_livekit_url(cls, value: str) -> str:
        if value == "":
            return value
        parsed = urlparse(value)
        if parsed.scheme not in {"ws", "wss"} or not parsed.netloc:
            raise ValueError("must be a ws:// or wss:// URL with a host")
        return value.rstrip("/")

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        # Managed PostgreSQL add-ons commonly hand out postgres:// or postgresql://.
        # Normalise those to the asyncpg driver the API actually uses.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+asyncpg://" + value.removeprefix(prefix)
                break
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("must be a PostgreSQL URL using the asyncpg driver")
        return value

    @field_validator("openrouter_base_url", "api_base_url")
    @classmethod
    def _validate_http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("must be an http:// or https:// URL with a host")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _validate_production_safety(self) -> Settings:
        if self.app_env != "production":
            return self
        problems: list[str] = []
        if not self.openrouter_api_key.strip():
            problems.append("OPENROUTER_API_KEY is required in production")
        if self.livekit_api_key == DEV_LIVEKIT_KEY or self.livekit_api_secret == DEV_LIVEKIT_SECRET:
            problems.append("development LIVEKIT credentials cannot be used in production")
        if self.internal_api_token == DEV_INTERNAL_TOKEN or len(self.internal_api_token) < 32:
            problems.append("INTERNAL_API_TOKEN must be a random value of at least 32 characters")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def has_openrouter_key(self) -> bool:
        return bool(self.openrouter_api_key.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def public_livekit_url(self) -> str:
        """The URL browsers should use to join a room."""
        return self.livekit_public_url or self.livekit_url

    @property
    def livekit_http_url(self) -> str:
        if self.livekit_url.startswith("wss://"):
            return "https://" + self.livekit_url.removeprefix("wss://")
        return "http://" + self.livekit_url.removeprefix("ws://")

    def require_openrouter(self) -> str:
        """Return the OpenRouter key or fail with an actionable message."""
        key = self.openrouter_api_key.strip()
        if not key:
            raise ConfigurationError(
                "OPENROUTER_API_KEY is not set. Add it to .env for live voice; "
                "leave it empty only for guided-demo and rubric-fallback modes."
            )
        return key


def _format_validation_error(exc: ValidationError) -> str:
    lines = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error["loc"]) or "configuration"
        lines.append(f"  - {location.upper()}: {error['msg']}")
    return "Invalid Margaret configuration:\n" + "\n".join(lines)


def load_settings(**overrides: Any) -> Settings:
    """Load settings, converting validation failures into readable errors."""
    try:
        return Settings(**overrides)
    except ValidationError as exc:
        raise ConfigurationError(_format_validation_error(exc)) from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return load_settings()
