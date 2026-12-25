from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from margaret_core.config import Settings

from scripts import live_smoke


def test_missing_key_is_pending_and_makes_no_client_call(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, openrouter_api_key="")

    result = live_smoke.run_live_smoke(settings, fixture_path=tmp_path / "missing.mp3")

    assert result["status"] == "pending"
    assert "OPENROUTER_API_KEY" in result["reason"]
    assert "no provider request was made" in result["reason"]


def test_live_smoke_calls_the_three_configured_models(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        openrouter_api_key="test-key",
        openrouter_base_url="https://openrouter.example/api/v1",
        stt_model="openai/gpt-transcribe",
        llm_model="deepseek/deepseek-v4.1-flash-1214",
        tts_model="heygen/heygen-voice-1-turbo",
        tts_voice="nadine",
    )
    fixture = tmp_path / "synthetic.wav"
    fixture.write_bytes(b"RIFF-fake-wave")
    seen: list[tuple[str, str, dict[str, str], bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-key"
        body = request.read()
        seen.append((request.method, str(request.url), dict(request.headers), body))
        if request.url.path.endswith("/audio/transcriptions"):
            assert b"gpt-transcribe" in body
            return httpx.Response(200, json={"text": "Hello Margaret, my name is Sam."})
        if request.url.path.endswith("/chat/completions"):
            payload = json.loads(body)
            assert payload["model"] == "deepseek/deepseek-v4.1-flash-1214"
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "ready"}}]},
            )
        if request.url.path.endswith("/audio/speech"):
            payload = json.loads(body)
            assert payload["model"] == "heygen/heygen-voice-1-turbo"
            assert payload["voice"] == "nadine"
            assert payload["response_format"] == "pcm"
            return httpx.Response(200, content=b"\x00\x01" * 100)
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        result = live_smoke.run_live_smoke(settings, client=client, fixture_path=fixture)
    finally:
        client.close()

    assert result["status"] == "ok"
    assert result["models"]["stt"] == "openai/gpt-transcribe"
    assert result["stt"]["transcript_chars"] == len("Hello Margaret, my name is Sam.")
    assert result["llm"]["reply_chars"] == len("ready")
    assert result["tts"] == {"bytes": 200, "format": "pcm", "voice": "nadine"}
    assert [url.rsplit("/api/v1", 1)[1] for _, url, _, _ in seen] == [
        "/audio/transcriptions",
        "/chat/completions",
        "/audio/speech",
    ]
    assert all(method == "POST" for method, _, _, _ in seen)
    assert "test-key" not in json.dumps(result)


def test_live_smoke_does_not_leak_the_key_on_provider_error() -> None:
    settings = Settings(
        _env_file=None,
        openrouter_api_key="test-key-should-not-leak",
        openrouter_base_url="https://openrouter.example/api/v1",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        result = live_smoke.run_live_smoke(settings, client=client)
    finally:
        client.close()

    assert result["status"] == "failed"
    assert result["provider_status"] == 401
    serialized = json.dumps(result)
    assert "test-key-should-not-leak" not in serialized
    assert "invalid key" not in serialized


def test_live_smoke_cli_exits_nonzero_without_a_key(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "")

    exit_code = live_smoke.main([])

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "pending" in captured.out.lower()
    assert "OPENROUTER_API_KEY" in captured.out
