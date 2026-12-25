from __future__ import annotations

from typing import Any

import pytest
from margaret_agent.providers import build_providers
from margaret_agent.tts import OpenRouterPCMStream, OpenRouterTTS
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
        assert bundle.tts.sample_rate == 44100
        assert isinstance(bundle.tts, OpenRouterTTS)
        assert bundle.llm._opts.extra_headers["X-Title"] == "Margaret practice prototype"
    finally:
        await bundle.aclose()


async def test_tts_sends_raw_speech_request_without_sse(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = build_providers(settings)
    calls: list[dict[str, Any]] = []
    audio = b"\x01\x00" * 4410

    class _Response:
        headers = {"content-type": "audio/pcm;rate=44100;channels=1"}
        request_id = "req_test"

        async def __aenter__(self) -> _Response:
            return self

        async def __aexit__(self, *args: Any) -> bool:
            del args
            return False

        async def iter_bytes(self) -> Any:
            yield audio[:2000]
            yield audio[2000:]

    def fake_create(**kwargs: Any) -> _Response:
        calls.append(kwargs)
        return _Response()

    try:
        monkeypatch.setattr(
            bundle.tts._client.audio.speech.with_streaming_response, "create", fake_create
        )
        stream = bundle.tts.synthesize("Hello Margaret")
        assert isinstance(stream, OpenRouterPCMStream)

        frame = await stream.collect()

        assert len(calls) == 1
        assert "stream_format" not in calls[0]
        assert calls[0]["model"] == "heygen/heygen-voice-1-turbo"
        assert calls[0]["voice"] == "nadine"
        assert calls[0]["response_format"] == "pcm"
        assert calls[0]["input"] == "Hello Margaret"
        assert frame.sample_rate == 44100
        assert frame.samples_per_channel >= 4410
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
