from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from app.main import create_app
from app.security import TokenBucketRateLimiter
from margaret_core.config import Settings
from margaret_core.models import Approach, Mode, Speaker
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine


@pytest.mark.asyncio
async def test_openapi_schema_lists_public_and_internal_operations(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["title"] == "Margaret API"
    expected_operations = {
        "/health": {"get"},
        "/ready": {"get"},
        "/api/demo": {"get"},
        "/api/sessions": {"post"},
        "/api/token": {"post"},
        "/api/sessions/{session_id}": {"get"},
        "/api/sessions/{session_id}/feedback": {"get"},
        "/api/sessions/{session_id}/finish": {"post"},
        "/api/internal/sessions/{session_id}/turns": {"post"},
        "/api/internal/sessions/{session_id}/state": {"post"},
        "/api/internal/sessions/{session_id}/finish": {"post"},
    }
    for path, methods in expected_operations.items():
        assert path in schema["paths"]
        assert methods <= set(schema["paths"][path])
    schemas = schema["components"]["schemas"]
    assert "JoinResponse" in schemas
    assert "FeedbackResponse" in schemas
    assert "TurnAppendRequest" in schemas
    assert "StateAppendRequest" in schemas


@pytest.mark.asyncio
async def test_demo_endpoint_serves_synthetic_guided_scenarios_without_auth(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/demo")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == "guided-margaret-shower-v1"
    assert payload["default_scenario_id"] == "main"
    assert "Synthetic guided demo" in payload["disclaimer"]
    assert "not a live AI session" in payload["disclaimer"]

    scenarios = {scenario["id"]: scenario for scenario in payload["scenarios"]}
    assert set(scenarios) == {
        "main",
        "contrast_rushed",
        "contrast_forceful",
        "support_example",
    }

    main = scenarios["main"]
    assert main["turns"][0]["speaker"] == Speaker.MARGARET
    assert "I'm Margaret" in main["turns"][0]["text"]
    assert main["state"]["mode"] == Mode.IN_CHARACTER
    assert main["state"]["consent_stage"] == "exploring"
    assert main["state"]["trust"] == 5
    assert main["state"]["student_facts"]["name"] == "Sam"
    assert "nursing student" in main["state"]["student_facts"]["role"]
    assert any("warm towel" in offer for offer in main["state"]["student_facts"]["offers"])
    assert main["debrief"]["support_required"] is False
    assert main["debrief"]["trainer_note"] is None
    assert {"communication", "consent", "dignity"} <= set(main["debrief"])
    assert all(turn["state"] for turn in main["turns"])

    rushed = scenarios["contrast_rushed"]
    assert rushed["state"]["counts"]["rushed"] == 2
    assert rushed["state"]["counts"]["respectful"] == 0
    assert rushed["state"]["trust"] == -2
    assert rushed["state"]["consent_stage"] == "not_ready"
    assert rushed["debrief"]["support_required"] is False

    forceful = scenarios["contrast_forceful"]
    assert forceful["state"]["counts"]["forceful"] == 2
    assert forceful["state"]["trust"] == -3
    assert forceful["state"]["consent_stage"] == "not_ready"
    assert forceful["state"]["consent_stage"] != "shower_agreed"
    assert forceful["debrief"]["support_required"] is False

    support = scenarios["support_example"]
    assert support["state"]["mode"] == Mode.OUT_OF_CHARACTER
    assert support["state"]["support_triggered_turn"] is not None
    assert support["support_required"] is True
    assert support["turns"][-1]["speaker"] == Speaker.COACH
    assert "Dr Priya Shah" in support["turns"][-1]["text"]
    assert "practice.support@example.invalid" in support["turns"][-1]["text"]
    assert support["debrief"]["support_required"] is True
    assert support["debrief"]["headline"] == "Your wellbeing comes first."
    assert "Dr Priya Shah" in support["debrief"]["trainer_note"]
    speakers = [turn["speaker"] for turn in support["turns"]]
    coach_index = speakers.index(Speaker.COACH)
    assert Speaker.MARGARET not in speakers[coach_index + 1 :]
    assert all(
        moment["quote"] in " \n ".join(turn["text"] for turn in support["turns"])
        or moment["quote"].rstrip("…") in " \n ".join(turn["text"] for turn in support["turns"])
        for moment in support["debrief"]["moments"]
    )


@pytest.mark.asyncio
async def test_session_creation_rate_limit_returns_429_with_retry_after(
    client_factory: Callable[..., Awaitable[httpx.AsyncClient]],
    settings: Settings,
) -> None:
    limited_settings = settings.model_copy(update={"rate_limit_per_minute": 2})
    client = await client_factory(app_settings=limited_settings)

    first = await client.post("/api/sessions")
    second = await client.post("/api/sessions")
    third = await client.post("/api/sessions")

    assert first.status_code == 201
    assert second.status_code == 201
    assert third.status_code == 429
    assert third.json() == {"detail": "rate limit exceeded"}
    assert int(third.headers["retry-after"]) >= 1
    assert third.headers["x-request-id"]

    token_response = await client.post(
        "/api/token",
        json={"session_id": first.json()["session_id"]},
    )
    assert token_response.status_code == 200


@pytest.mark.asyncio
async def test_oversized_request_is_rejected_before_route_runs(
    client_factory: Callable[..., Awaitable[httpx.AsyncClient]],
    settings: Settings,
    session_factory: Any,
) -> None:
    limited_settings = settings.model_copy(update={"max_request_bytes": 1024})
    client = await client_factory(app_settings=limited_settings)

    too_large = await client.post(
        "/api/sessions",
        json={"scenario": "margaret_shower", "padding": "x" * 2000},
    )
    assert too_large.status_code == 413
    assert too_large.json() == {"detail": "request body too large"}
    assert too_large.headers["x-request-id"]

    async with session_factory() as db:
        from app.db import SessionRow

        count = await db.scalar(select(func.count()).select_from(SessionRow))
        assert count == 0

    accepted = await client.post("/api/sessions", json={"scenario": "margaret_shower"})
    assert accepted.status_code == 201


@pytest.mark.asyncio
async def test_request_ids_are_propagated_or_generated(
    client: httpx.AsyncClient,
) -> None:
    supplied = await client.get("/health", headers={"X-Request-ID": "trace.abc-123"})
    assert supplied.status_code == 200
    assert supplied.headers["x-request-id"] == "trace.abc-123"

    invalid = await client.get("/health", headers={"X-Request-ID": "bad id!"})
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["x-request-id"])

    missing = await client.get("/health")
    assert re.fullmatch(r"[0-9a-f]{32}", missing.headers["x-request-id"])


@pytest.mark.asyncio
async def test_structured_request_logging_contains_request_context(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.main as main_module

    dispatched: list[str] = []
    monkeypatch.setattr(
        main_module.logger,
        "info",
        lambda message, *args, **kwargs: dispatched.append(str(message)),
    )

    response = await client.get("/health", headers={"X-Request-ID": "trace-log"})

    assert response.status_code == 200
    completed = [json.loads(message) for message in dispatched]
    event = next(entry for entry in completed if entry["event"] == "request_completed")
    assert event["request_id"] == "trace-log"
    assert event["method"] == "GET"
    assert event["path"] == "/health"
    assert event["status_code"] == 200
    assert isinstance(event["duration_ms"], (int, float))
    assert event["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_unhandled_error_is_logged_as_structured_failure(
    settings: Settings,
    engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.main as main_module

    application = create_app(settings, engine=engine)

    @application.get("/boom")
    async def boom() -> dict[str, str]:
        raise RuntimeError("test explosion")

    failures: list[str] = []
    monkeypatch.setattr(
        main_module.logger,
        "exception",
        lambda message, *args, **kwargs: failures.append(str(message)),
    )
    monkeypatch.setattr(main_module.logger, "info", lambda *args, **kwargs: None)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/boom", headers={"X-Request-ID": "trace-boom"})

    assert response.status_code == 500
    assert len(failures) == 1
    event = json.loads(failures[0])
    assert event["event"] == "request_failed"
    assert event["request_id"] == "trace-boom"
    assert event["method"] == "GET"
    assert event["path"] == "/boom"
    assert event["status_code"] == 500
    assert event["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_token_bucket_refills_and_tracks_keys_independently() -> None:
    now = [100.0]
    limiter = TokenBucketRateLimiter(60, burst=2, clock=lambda: now[0])

    assert limiter.allow("student-a")[0] is True
    assert limiter.allow("student-a")[0] is True
    allowed, retry_after = limiter.allow("student-a")
    assert allowed is False
    assert 0.9 <= retry_after <= 1.0
    assert limiter.allow("student-b")[0] is True

    now[0] += 1.0
    assert limiter.allow("student-a")[0] is True
    assert limiter.allow("student-a")[0] is False


def test_token_bucket_validates_configuration() -> None:
    with pytest.raises(ValueError, match="positive"):
        TokenBucketRateLimiter(0)
    with pytest.raises(ValueError, match="at least 1"):
        TokenBucketRateLimiter(10, burst=0)


def test_demo_uses_expected_core_enums() -> None:
    from app.demo import build_demo_payload

    payload = build_demo_payload("Trainer Test", "Handbook Test")
    approaches = {
        turn["approach"]
        for scenario in payload["scenarios"]
        for turn in scenario["turns"]
        if turn["approach"] is not None
    }
    assert approaches <= {approach.value for approach in Approach}
    assert "respectful" in approaches
    assert "rushed" in approaches
    assert "forceful" in approaches
