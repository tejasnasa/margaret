from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
import jwt
import pytest
from app.db import FeedbackRow, SessionRow
from app.llm import GeneratedFeedback
from margaret_core.config import Settings
from margaret_core.models import (
    ConversationState,
    DimensionFeedback,
    FeedbackReport,
    Moment,
    Speaker,
    TranscriptTurn,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _create_session(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post("/api/sessions")
    assert response.status_code == 201, response.text
    return response.json()


async def _append_turn(
    client: httpx.AsyncClient,
    session_id: str,
    headers: dict[str, str],
    *,
    client_turn_id: str,
    speaker: str,
    text: str,
    approach: str | None = None,
) -> httpx.Response:
    payload: dict[str, Any] = {
        "client_turn_id": client_turn_id,
        "speaker": speaker,
        "text": text,
    }
    if approach is not None:
        payload["approach"] = approach
    return await client.post(
        f"/api/internal/sessions/{session_id}/turns",
        headers=headers,
        json=payload,
    )


def _assert_grounded(report: dict[str, Any], transcript: list[dict[str, Any]]) -> None:
    joined = " ".join(
        " ".join(turn["text"].replace("…", " ").split()).lower() for turn in transcript
    )
    for moment in report["moments"]:
        quote = " ".join(moment["quote"].replace("…", " ").split()).lower()
        assert quote
        assert quote in joined


def _bare_report(*, support_required: bool = False) -> FeedbackReport:
    return FeedbackReport(
        headline="Unverified model headline",
        summary="Unverified model summary",
        communication=DimensionFeedback(score=1, observation="x", tip="y"),
        consent=DimensionFeedback(score=1, observation="x", tip="y"),
        dignity=DimensionFeedback(score=1, observation="x", tip="y"),
        moments=[
            Moment(
                speaker=Speaker.STUDENT,
                quote="A sentence the student never actually said",
                why="Invented moment",
            )
        ],
        support_required=support_required,
        trainer_note=None,
    )


@pytest.mark.asyncio
async def test_create_session_returns_join_details_and_valid_token(
    client: httpx.AsyncClient,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    response = await client.post("/api/sessions")

    assert response.status_code == 201
    assert response.headers["x-request-id"]
    body = response.json()
    session_id = uuid.UUID(body["session_id"])
    assert body["scenario"] == "margaret_shower"
    assert body["status"] == "active"
    assert body["room_name"].startswith("margaret-")
    assert body["participant_identity"].startswith("student-")
    assert body["livekit_url"] == "wss://public.example.test"
    assert body["has_live_voice"] is False
    assert body["demo_available"] is True

    claims = jwt.decode(
        body["token"],
        settings.livekit_api_secret,
        algorithms=["HS256"],
        audience=None,
    )
    assert claims["iss"] == settings.livekit_api_key
    assert claims["sub"] == body["participant_identity"]
    assert claims["name"] == "Care student"
    assert claims["video"] == {
        "roomJoin": True,
        "room": body["room_name"],
        "canPublish": True,
        "canSubscribe": True,
        "canPublishData": True,
    }
    metadata = json.loads(claims["metadata"])
    assert metadata == {"session_id": str(session_id)}
    agent = claims["roomConfig"]["agents"][0]
    assert agent["agentName"] == "margaret"
    assert json.loads(agent["metadata"]) == {"session_id": str(session_id)}
    assert claims["roomConfig"]["maxParticipants"] == 2

    expires_at = datetime.fromisoformat(body["expires_at"])
    token_expiry = datetime.fromtimestamp(claims["exp"], tz=UTC)
    assert abs((token_expiry - expires_at).total_seconds()) < 2
    assert abs((expires_at - datetime.now(UTC)).total_seconds() - 3600) < 30

    async with session_factory() as db:
        rows = (await db.scalars(select(SessionRow))).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.id == session_id
        assert row.room_name == body["room_name"]
        assert row.participant_identity == body["participant_identity"]
        assert row.status == "active"
        assert row.ended_at is None
        assert row.support_required is False


@pytest.mark.asyncio
async def test_create_session_accepts_explicit_scenario_and_rejects_unknown(
    client: httpx.AsyncClient,
) -> None:
    accepted = await client.post("/api/sessions", json={"scenario": "margaret_shower"})
    assert accepted.status_code == 201
    rejected = await client.post("/api/sessions", json={"scenario": "other_resident"})
    assert rejected.status_code == 422


@pytest.mark.asyncio
async def test_live_voice_flag_reflects_presence_of_openrouter_key(
    client_factory: Any,
    settings: Settings,
) -> None:
    with_key = settings.model_copy(update={"openrouter_api_key": "test-key"})
    configured = await client_factory(app_settings=with_key)

    response = await configured.post("/api/sessions")

    assert response.status_code == 201
    assert response.json()["has_live_voice"] is True


@pytest.mark.asyncio
async def test_token_refresh_and_errors(
    client: httpx.AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _create_session(client)

    refreshed = await client.post("/api/token", json={"session_id": session["session_id"]})
    assert refreshed.status_code == 200
    refreshed_body = refreshed.json()
    assert refreshed_body["session_id"] == session["session_id"]
    assert refreshed_body["room_name"] == session["room_name"]
    assert refreshed_body["participant_identity"] == session["participant_identity"]
    assert (
        jwt.decode(
            refreshed_body["token"],
            "test-livekit-secret-0123456789abcdef",
            algorithms=["HS256"],
            audience=None,
        )["video"]["room"]
        == session["room_name"]
    )

    unknown = await client.post("/api/token", json={"session_id": str(uuid.uuid4())})
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": "session not found"}

    malformed = await client.post("/api/token", json={"session_id": "not-a-uuid"})
    assert malformed.status_code == 422

    finished = await client.post(f"/api/sessions/{session['session_id']}/finish")
    assert finished.status_code == 200

    ended = await client.post("/api/token", json={"session_id": session["session_id"]})
    assert ended.status_code == 409
    assert ended.json() == {"detail": "session has ended"}

    async with session_factory() as db:
        row = await db.get(SessionRow, uuid.UUID(session["session_id"]))
        assert row is not None
        assert row.status == "ended"
        assert row.ended_at is not None


@pytest.mark.asyncio
async def test_session_detail_and_feedback_before_finish(
    client: httpx.AsyncClient,
) -> None:
    session = await _create_session(client)
    session_id = session["session_id"]

    detail = await client.get(f"/api/sessions/{session_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["session_id"] == session_id
    assert body["scenario"] == "margaret_shower"
    assert body["status"] == "active"
    assert body["ended_at"] is None
    assert body["finish_reason"] is None
    assert body["support_required"] is False
    assert body["state"] == ConversationState().model_dump(mode="json")
    assert body["transcript"] == []
    assert body["feedback_available"] is False

    missing = await client.get(f"/api/sessions/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "session not found"}
    malformed = await client.get("/api/sessions/not-a-uuid")
    assert malformed.status_code == 422

    not_ready = await client.get(f"/api/sessions/{session_id}/feedback")
    assert not_ready.status_code == 409
    assert not_ready.json() == {"detail": "feedback not ready"}
    missing_feedback = await client.get(f"/api/sessions/{uuid.uuid4()}/feedback")
    assert missing_feedback.status_code == 404
    assert missing_feedback.json() == {"detail": "session not found"}


@pytest.mark.asyncio
async def test_public_finish_produces_grounded_rubric_feedback_and_is_idempotent(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _create_session(client)
    session_id = session["session_id"]

    first = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="turn-1",
        speaker="student",
        text="Hello Margaret. My name is Sam. Take your time. What would help you feel comfortable?",
        approach="respectful",
    )
    assert first.status_code == 201
    second = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="turn-2",
        speaker="margaret",
        text="A warm towel would be lovely, Sam.",
    )
    assert second.status_code == 201
    third = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="turn-3",
        speaker="student",
        text="I can get you a warm towel and leave the shower for another time. It's your choice.",
        approach="respectful",
    )
    assert third.status_code == 201

    finished = await client.post(f"/api/sessions/{session_id}/finish")
    assert finished.status_code == 200
    body = finished.json()
    assert body["session_id"] == session_id
    assert body["source"] == "fallback"
    assert body["model"] is None
    assert body["prompt_tokens"] == 0
    assert body["completion_tokens"] == 0
    report = body["feedback"]
    assert set(report) >= {
        "headline",
        "summary",
        "communication",
        "consent",
        "dignity",
        "moments",
        "support_required",
        "trainer_note",
    }
    assert report["support_required"] is False
    assert report["trainer_note"] is None
    assert report["headline"] == "You gave Margaret room to be heard."
    for dimension in ("communication", "consent", "dignity"):
        assert 1 <= report[dimension]["score"] <= 5
        assert report[dimension]["observation"]
        assert report[dimension]["tip"]
    assert report["moments"]

    detail = await client.get(f"/api/sessions/{session_id}")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["status"] == "ended"
    assert detail_body["finish_reason"] == "student_ended"
    assert detail_body["ended_at"] is not None
    assert detail_body["feedback_available"] is True
    assert detail_body["support_required"] is False
    assert len(detail_body["transcript"]) == 3
    assert [turn["sequence"] for turn in detail_body["transcript"]] == [1, 2, 3]
    assert detail_body["state"]["student_turns"] == 2
    assert detail_body["state"]["counts"]["respectful"] == 2
    assert detail_body["state"]["student_facts"]["name"] == "Sam"
    assert detail_body["state"]["student_facts"]["role"] is None
    assert any("warm towel" in offer for offer in detail_body["state"]["student_facts"]["offers"])
    _assert_grounded(report, detail_body["transcript"])

    fetched = await client.get(f"/api/sessions/{session_id}/feedback")
    assert fetched.status_code == 200
    assert fetched.json() == body

    ended_at = detail_body["ended_at"]
    repeated = await client.post(
        f"/api/sessions/{session_id}/finish",
        json={"reason": "different_reason"},
    )
    assert repeated.status_code == 200
    assert repeated.json() == body

    async with session_factory() as db:
        feedback_count = await db.scalar(select(func.count()).select_from(FeedbackRow))
        assert feedback_count == 1
        row = await db.get(SessionRow, uuid.UUID(session_id))
        assert row is not None
        assert row.finish_reason == "student_ended"
        assert row.ended_at is not None
        assert row.ended_at == datetime.fromisoformat(ended_at)
        assert row.support_required is False


@pytest.mark.asyncio
async def test_finish_uses_saved_state_snapshot_when_present(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    session = await _create_session(client)
    session_id = session["session_id"]
    state = ConversationState(
        trust=3,
        student_turns=1,
        student_facts={"name": "Sam"},
    ).model_dump(mode="json")

    snapshot = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": state, "client_snapshot_id": "snap-1"},
    )
    assert snapshot.status_code == 201

    finished = await client.post(f"/api/sessions/{session_id}/finish")
    assert finished.status_code == 200
    report = finished.json()["feedback"]
    assert report["support_required"] is False
    assert report["moments"] == []

    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["state"]["trust"] == 3
    assert detail["state"]["student_facts"]["name"] == "Sam"


@pytest.mark.asyncio
async def test_finish_with_llm_output_overrides_support_and_rejects_ungrounded_moments(
    client_factory: Any,
    internal_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    calls: list[tuple[ConversationState, list[TranscriptTurn], Settings]] = []

    async def fake_generator(
        state: ConversationState,
        transcript: Sequence[TranscriptTurn],
        app_settings: Settings,
    ) -> GeneratedFeedback:
        calls.append((state, list(transcript), app_settings))
        return GeneratedFeedback(
            report=_bare_report(support_required=False),
            source="llm",
            model="fake/model",
            prompt_tokens=100,
            completion_tokens=40,
        )

    client = await client_factory(feedback_generator=fake_generator)
    session = await _create_session(client)
    session_id = session["session_id"]
    first = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="t1",
        speaker="margaret",
        text="Are you all right, love?",
    )
    assert first.status_code == 201
    second = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="t2",
        speaker="student",
        text="I'm having a panic attack.",
        approach="forceful",
    )
    assert second.status_code == 201

    finished = await client.post(f"/api/sessions/{session_id}/finish")
    assert finished.status_code == 200
    body = finished.json()
    assert body["source"] == "llm"
    assert body["model"] == "fake/model"
    assert body["prompt_tokens"] == 100
    assert body["completion_tokens"] == 40
    report = body["feedback"]
    assert report["support_required"] is True
    assert report["headline"] == "Your wellbeing comes first."
    assert "role-play stopped" in report["summary"]
    assert "Dr Priya Shah" in report["trainer_note"]
    assert "practice.support@example.invalid" in report["trainer_note"]
    for dimension in ("communication", "consent", "dignity"):
        assert report[dimension]["score"] >= 3
    assert report["moments"]
    transcript = (await client.get(f"/api/sessions/{session_id}")).json()["transcript"]
    _assert_grounded(report, transcript)
    assert any(moment["quote"] == "I'm having a panic attack." for moment in report["moments"])

    assert len(calls) == 1
    state, transcript_arg, app_settings = calls[0]
    assert state.support_required is True
    assert state.is_out_of_character is True
    assert len(transcript_arg) == 2
    assert app_settings.internal_api_token == "test-internal-token-0123456789abcdef"

    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["support_required"] is True
    assert detail["feedback_available"] is True

    async with session_factory() as db:
        row = await db.scalar(select(FeedbackRow))
        assert row is not None
        assert row.source == "llm"
        assert row.model == "fake/model"
        assert row.prompt_tokens == 100
        assert row.completion_tokens == 40


@pytest.mark.asyncio
async def test_finish_strips_unsupported_support_claim_and_unverified_scores_on_calm_chat(
    client_factory: Any,
    internal_headers: dict[str, str],
) -> None:
    async def fake_generator(
        state: ConversationState,
        transcript: Sequence[TranscriptTurn],
        app_settings: Settings,
    ) -> GeneratedFeedback:
        del state, transcript, app_settings
        return GeneratedFeedback(
            report=_bare_report(support_required=True),
            source="llm",
            model="fake/model",
            prompt_tokens=10,
            completion_tokens=5,
        )

    client = await client_factory(feedback_generator=fake_generator)
    session = await _create_session(client)
    session_id = session["session_id"]
    appended = await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="t1",
        speaker="student",
        text="Take your time. What would make you more comfortable?",
        approach="respectful",
    )
    assert appended.status_code == 201

    finished = await client.post(f"/api/sessions/{session_id}/finish")
    assert finished.status_code == 200
    report = finished.json()["feedback"]
    assert report["support_required"] is False
    assert report["trainer_note"] is None
    assert report["headline"] == "You gave Margaret room to be heard."
    _assert_grounded(report, (await client.get(f"/api/sessions/{session_id}")).json()["transcript"])


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["raises", "wrong_type"])
async def test_finish_falls_back_when_injected_generator_fails(
    client_factory: Any,
    internal_headers: dict[str, str],
    failure_kind: str,
) -> None:
    invoked = 0

    async def failing_generator(
        state: ConversationState,
        transcript: Sequence[TranscriptTurn],
        app_settings: Settings,
    ) -> GeneratedFeedback:
        nonlocal invoked
        del state, transcript, app_settings
        invoked += 1
        if failure_kind == "raises":
            raise RuntimeError("provider unavailable")
        return "not-a-generated-feedback"  # type: ignore[return-value]

    client = await client_factory(feedback_generator=failing_generator)
    session = await _create_session(client)
    session_id = session["session_id"]
    await _append_turn(
        client,
        session_id,
        internal_headers,
        client_turn_id="t1",
        speaker="student",
        text="Take your time. I'm here to listen.",
        approach="respectful",
    )

    finished = await client.post(f"/api/sessions/{session_id}/finish")

    assert finished.status_code == 200
    assert invoked == 1
    assert finished.json()["source"] == "fallback"
    assert finished.json()["model"] is None
    assert finished.json()["feedback"]["support_required"] is False


@pytest.mark.asyncio
async def test_concurrent_finish_requests_generate_one_feedback_row(
    client_factory: Any,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    calls = 0

    async def slow_generator(
        state: ConversationState,
        transcript: Sequence[TranscriptTurn],
        app_settings: Settings,
    ) -> GeneratedFeedback:
        nonlocal calls
        del state, transcript, app_settings
        calls += 1
        await asyncio.sleep(0.05)
        return GeneratedFeedback(
            report=_bare_report(support_required=False),
            source="llm",
            model="fake/model",
            prompt_tokens=12,
            completion_tokens=8,
        )

    client = await client_factory(feedback_generator=slow_generator)
    session = await _create_session(client)
    session_id = session["session_id"]

    first, second = await asyncio.gather(
        client.post(f"/api/sessions/{session_id}/finish"),
        client.post(f"/api/sessions/{session_id}/finish"),
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert calls == 1
    async with session_factory() as db:
        assert await db.scalar(select(func.count()).select_from(FeedbackRow)) == 1


@pytest.mark.asyncio
async def test_finish_unknown_session_is_404(client: httpx.AsyncClient) -> None:
    response = await client.post(f"/api/sessions/{uuid.uuid4()}/finish")

    assert response.status_code == 404
    assert response.json() == {"detail": "session not found"}
