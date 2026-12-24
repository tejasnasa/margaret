from __future__ import annotations

import pytest
from margaret_agent.providers import build_providers
from margaret_core.config import ConfigurationError, Settings


def _base_url(component: object) -> str:
    client = component._client  # type: ignore[attr-defined]
    return str(client.base_url).rstrip("/")


async def test_provider_factory_uses_exact_models_and_openrouter(settings: Settings) -> None:
    bundle = build_providers(settings)
    try:
        assert bundle.stt.model == "openai/gpt-transcribe"
        assert bundle.llm.model == "deepseek/deepseek-v4.1-flash-1214"
        assert bundle.tts.model == "heygen/heygen-voice-1-turbo"

        assert bundle.stt.provider == "openrouter.ai"
        assert bundle.llm.provider == "openrouter.ai"
        assert bundle.tts.provider == "openrouter.ai"

        assert _base_url(bundle.stt) == settings.openrouter_base_url
        assert _base_url(bundle.llm) == settings.openrouter_base_url
        assert _base_url(bundle.tts) == settings.openrouter_base_url

        assert bundle.stt.capabilities.streaming is False
        assert bundle.tts._opts.voice == "nadine"
        assert bundle.tts._opts.response_format == "pcm"
        assert bundle.llm._opts.extra_headers["X-Title"] == "Margaret practice prototype"
    finally:
        await bundle.aclose()


def test_provider_factory_requires_openrouter_key() -> None:
    settings = Settings(
        _env_file=None,
        app_env="local",
        openrouter_api_key="",
        api_base_url="http://api.test:8000",
    )
    with pytest.raises(ConfigurationError, match="OPENROUTER_API_KEY"):
        build_providers(settings)
