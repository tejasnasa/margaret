from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import pytest
from margaret_agent.persistence import AgentApiClient, PersistenceError
from margaret_core.config import Settings
from margaret_core.models import Approach, ConversationState, Speaker

SESSION_ID = "11111111-1111-4111-8111-111111111111"


class SleepRecorder:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


def _body(request: httpx.Request) -> dict[str, Any]:
    value = json.loads(request.content)
    assert isinstance(value, dict)
    return value


async def test_append_turn_retries_transient_failure_and_sends_internal_contract(
    settings: Settings,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(503, json={"detail": "starting up"})
        return httpx.Response(201, json={"id": "turn-1", "sequence": 2})

    sleep = SleepRecorder()
    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = AgentApiClient(
            settings,
            http_client=http,
            sleep=sleep,
            max_attempts=3,
            retry_delay=0.25,
        )
        result = await client.append_turn(
            SESSION_ID,
            client_turn_id=f"{SESSION_ID}-turn-1",
            speaker=Speaker.STUDENT,
            text="Hello Margaret.",
            approach=Approach.RESPECTFUL,
        )

    assert result == {"id": "turn-1", "sequence": 2}
    assert len(requests) == 2
    assert sleep.delays == [0.25]
    for request in requests:
        assert request.headers["X-Internal-Token"] == settings.internal_api_token
        assert str(request.url) == (
            f"{settings.api_base_url}/api/internal/sessions/{SESSION_ID}/turns"
        )
        assert _body(request) == {
            "client_turn_id": f"{SESSION_ID}-turn-1",
            "speaker": "student",
            "text": "Hello Margaret.",
            "approach": "respectful",
        }


async def test_append_turn_retries_transport_errors(settings: Settings) -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(201, json={"id": "turn-1"})

    sleep = SleepRecorder()
    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = AgentApiClient(
            settings,
            http_client=http,
            sleep=sleep,
            max_attempts=3,
            retry_delay=0.1,
        )
        result = await client.append_turn(
            SESSION_ID,
            client_turn_id="turn-1",
            speaker=Speaker.STUDENT,
            text="Hello.",
            approach=Approach.NEUTRAL,
        )

    assert result["id"] == "turn-1"
    assert attempts == 2
    assert sleep.delays == [0.1]


async def test_non_retryable_error_fails_immediately(settings: Settings) -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(422, json={"detail": "invalid payload"})

    sleep = SleepRecorder()
    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = AgentApiClient(
            settings,
            http_client=http,
            sleep=sleep,
            max_attempts=3,
            retry_delay=0.1,
        )
        with pytest.raises(PersistenceError) as exc_info:
            await client.append_turn(
                SESSION_ID,
                client_turn_id="turn-1",
                speaker=Speaker.STUDENT,
                text="Hello.",
                approach=Approach.NEUTRAL,
            )

    assert exc_info.value.status_code == 422
    assert attempts == 1
    assert sleep.delays == []


async def test_retry_budget_is_bounded_and_backoff_grows(settings: Settings) -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(502, json={"detail": "bad gateway"})

    sleep = SleepRecorder()
    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = AgentApiClient(
            settings,
            http_client=http,
            sleep=sleep,
            max_attempts=3,
            retry_delay=0.1,
        )
        with pytest.raises(PersistenceError):
            await client.finish(SESSION_ID, reason="student_requested")

    assert attempts == 3
    assert sleep.delays == [0.1, 0.2]


async def test_append_state_and_finish_payloads(settings: Settings) -> None:
    captured: list[tuple[str, dict[str, Any]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((request.url.path, _body(request)))
        return httpx.Response(201, json={"ok": True})

    transport = httpx.MockTransport(handler)
    state = ConversationState(student_turns=2)
    snapshot_id = f"{SESSION_ID}-snap-2"
    async with httpx.AsyncClient(transport=transport) as http:
        client = AgentApiClient(settings, http_client=http)
        await client.append_state(
            uuid.UUID(SESSION_ID),
            state=state,
            client_snapshot_id=snapshot_id,
        )
        await client.finish(uuid.UUID(SESSION_ID), reason="student_requested")

    assert captured[0][0] == f"/api/internal/sessions/{SESSION_ID}/state"
    assert captured[0][1] == {
        "state": state.model_dump(mode="json"),
        "client_snapshot_id": snapshot_id,
    }
    assert captured[1] == (
        f"/api/internal/sessions/{SESSION_ID}/finish",
        {"reason": "student_requested"},
    )


async def test_owned_client_closes(settings: Settings) -> None:
    client = AgentApiClient(settings)
    await client.aclose()
    assert client._client.is_closed


def test_invalid_retry_configuration(settings: Settings) -> None:
    with pytest.raises(ValueError, match="max_attempts"):
        AgentApiClient(settings, max_attempts=0)
