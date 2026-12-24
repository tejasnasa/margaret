from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from app.llm import GeneratedFeedback, generate_feedback
from margaret_core.config import Settings
from margaret_core.feedback import build_fallback_feedback
from margaret_core.models import ConversationState, TranscriptTurn

TRANSCRIPT = [
    TranscriptTurn(speaker="student", text="Would a warm towel help?", approach="respectful"),
    TranscriptTurn(speaker="margaret", text="A warm towel would be kind."),
]


def _settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "app_env": "test",
        "openrouter_api_key": "test-openrouter-key",
        "trainer_name": "Trainer Test",
        "trainer_contact": "Handbook Test",
    }
    values.update(overrides)
    return Settings(**values)


def _report():
    return build_fallback_feedback(
        ConversationState(),
        TRANSCRIPT,
        trainer_name="Trainer Test",
        trainer_contact="Handbook Test",
    )


def _completion(content: Any, usage: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "choices": [{"message": {"content": content}}],
    }
    if usage is not None:
        payload["usage"] = usage
    return payload


@pytest.mark.asyncio
async def test_missing_key_returns_rubric_fallback_without_network() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"unexpected network request: {request.url}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail)) as client:
        result = await generate_feedback(
            ConversationState(),
            TRANSCRIPT,
            _settings(openrouter_api_key=""),
            http_client=client,
        )

    assert isinstance(result, GeneratedFeedback)
    assert result.source == "fallback"
    assert result.model is None
    assert result.prompt_tokens == 0
    assert result.completion_tokens == 0
    assert result.report == _report()


@pytest.mark.asyncio
async def test_llm_success_sends_expected_payload_and_records_usage() -> None:
    report = _report()
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        captured["referer"] = request.headers.get("http-referer")
        captured["title"] = request.headers.get("x-title")
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json=_completion(
                json.dumps(report.model_dump(mode="json")),
                {"prompt_tokens": 321, "completion_tokens": 123},
            ),
            request=request,
        )

    settings = _settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, settings, http_client=client
        )

    assert result.source == "llm"
    assert result.report == report
    assert result.model == settings.llm_model
    assert result.prompt_tokens == 321
    assert result.completion_tokens == 123

    assert captured["url"] == f"{settings.openrouter_base_url}/chat/completions"
    assert captured["authorization"] == "Bearer test-openrouter-key"
    assert captured["referer"] == "http://localhost:3000"
    assert captured["title"] == "Margaret practice prototype"
    payload = captured["payload"]
    assert payload["model"] == "deepseek/deepseek-v4.1-flash-1214"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning"] == {"effort": "none"}
    assert payload["max_tokens"] == 1400
    assert payload["temperature"] == 0.2
    assert [message["role"] for message in payload["messages"]] == ["system", "user"]
    assert "STUDENT [approach: respectful]" in payload["messages"][1]["content"]


@pytest.mark.asyncio
async def test_fenced_json_response_is_accepted() -> None:
    report = _report()
    content = "```json\n" + json.dumps(report.model_dump(mode="json")) + "\n```"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_completion(content), request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "llm"
    assert result.report == report


@pytest.mark.asyncio
async def test_malformed_usage_values_are_sanitised() -> None:
    report = _report()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_completion(
                json.dumps(report.model_dump(mode="json")),
                {"prompt_tokens": True, "completion_tokens": -4},
            ),
            request=request,
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "llm"
    assert result.prompt_tokens == 0
    assert result.completion_tokens == 0


@pytest.mark.asyncio
async def test_http_error_falls_back_to_rubric() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "upstream unavailable"}, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "fallback"
    assert result.report == _report()


@pytest.mark.asyncio
async def test_timeout_falls_back_to_rubric() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("upstream timed out", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "fallback"
    assert result.report == _report()


@pytest.mark.asyncio
async def test_non_json_http_body_falls_back_to_rubric() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"<html>upstream proxy error</html>",
            headers={"content-type": "text/html"},
            request=request,
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "fallback"
    assert result.report == _report()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "body",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ""}}]},
        {"choices": [{"message": {"content": "not json"}}]},
        {"choices": [{"message": {"content": json.dumps({"headline": "Incomplete"})}}]},
        {"choices": [{"message": {"content": json.dumps([])}}]},
    ],
)
async def test_invalid_structured_output_falls_back_to_rubric(
    body: dict[str, Any],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await generate_feedback(
            ConversationState(), TRANSCRIPT, _settings(), http_client=client
        )

    assert result.source == "fallback"
    assert result.model is None
    assert result.report == _report()
