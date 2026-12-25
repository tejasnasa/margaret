from __future__ import annotations

import pytest
from margaret_core.config import (
    DEV_INTERNAL_TOKEN,
    ConfigurationError,
    Settings,
    load_settings,
)


def test_local_defaults_are_safe_and_match_the_selected_providers() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_env == "local"
    assert settings.livekit_url == "ws://localhost:7880"
    assert settings.stt_model == "openai/gpt-transcribe"
    assert settings.llm_model == "deepseek/deepseek-v4.1-flash-1214"
    assert settings.tts_model == "heygen/heygen-voice-1-turbo"
    assert settings.tts_voice == "nadine"
    assert settings.tts_response_format == "pcm"
    assert settings.tts_sample_rate == 44100
    assert settings.has_openrouter_key is False
    assert settings.cors_origin_list == ["http://localhost:3000"]


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud/")
    monkeypatch.setenv("TTS_VOICE", "meredith")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, https://margaret.example")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    settings = Settings(_env_file=None)

    assert settings.livekit_url == "wss://example.livekit.cloud"
    assert settings.tts_voice == "meredith"
    assert settings.cors_origin_list == [
        "http://localhost:3000",
        "https://margaret.example",
    ]
    assert settings.has_openrouter_key is True


@pytest.mark.parametrize(
    ("variable", "value", "expected"),
    [
        ("LIVEKIT_URL", "http://localhost:7880", "LIVEKIT_URL"),
        ("DATABASE_URL", "sqlite+aiosqlite:///tmp.db", "DATABASE_URL"),
        ("OPENROUTER_BASE_URL", "not-a-url", "OPENROUTER_BASE_URL"),
        ("MAX_TURN_CHARS", "5", "MAX_TURN_CHARS"),
    ],
)
def test_invalid_values_fail_with_readable_field_names(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
    expected: str,
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings(_env_file=None)

    message = str(exc_info.value)
    assert "Invalid Margaret configuration" in message
    assert expected in message


def test_env_local_overrides_dotenv(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("TRAINER_NAME", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "OPENROUTER_API_KEY=from-env\nTRAINER_NAME=From Env\n", encoding="utf-8"
    )
    (tmp_path / ".env.local").write_text(
        "OPENROUTER_API_KEY=from-local\n", encoding="utf-8"
    )

    settings = Settings()

    assert settings.openrouter_api_key == "from-local"
    assert settings.trainer_name == "From Env"


def test_managed_postgres_urls_are_normalised_to_asyncpg() -> None:
    render_style = Settings(
        _env_file=None,
        database_url="postgres://margaret:secret@db.example/margaret?sslmode=require",
    )
    heroku_style = Settings(
        _env_file=None,
        database_url="postgresql://margaret:secret@db.example/margaret",
    )

    assert render_style.database_url == (
        "postgresql+asyncpg://margaret:secret@db.example/margaret?sslmode=require"
    )
    assert heroku_style.database_url == "postgresql+asyncpg://margaret:secret@db.example/margaret"


def test_missing_openrouter_key_is_reported_only_when_requested() -> None:
    settings = Settings(_env_file=None, openrouter_api_key="")

    with pytest.raises(ConfigurationError, match="OPENROUTER_API_KEY is not set"):
        settings.require_openrouter()


def test_production_rejects_development_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("INTERNAL_API_TOKEN", DEV_INTERNAL_TOKEN)

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings(_env_file=None)

    message = str(exc_info.value)
    assert "OPENROUTER_API_KEY is required in production" in message
    assert "LIVEKIT credentials" in message
    assert "INTERNAL_API_TOKEN" in message


def test_production_accepts_explicit_secure_configuration() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        openrouter_api_key="test-key",
        livekit_api_key="prod-key",
        livekit_api_secret="prod-secret",
        internal_api_token="x" * 48,
    )

    assert settings.app_env == "production"
    assert settings.livekit_http_url == "http://localhost:7880"
