from __future__ import annotations

import asyncio
import uuid
from typing import Any

import httpx
import pytest
from margaret_core.models import ConversationState, Mode
from margaret_core.state import reduce_student_turn
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _create_session(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post("/api/sessions")
    assert response.status_code == 201, response.text
    return response.json()


def _turn_payload(
    client_turn_id: str,
    *,
    speaker: str = "student",
    text: str = "Take your time. What would help?",
    approach: str | None = "respectful",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "client_turn_id": client_turn_id,
        "speaker": speaker,
        "text": text,
    }
    if approach is not None:
        payload["approach"] = approach
    return payload


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path_suffix", "payload"),
    [
        ("turns", _turn_payload("t1")),
        ("state", {"state": ConversationState().model_dump(mode="json")}),
        ("finish", None),
    ],
)
async def test_internal_routes_require_the_shared_token(
    client: httpx.AsyncClient,
    path_suffix: str,
    payload: dict[str, Any] | None,
) -> None:
    session_id = str(uuid.uuid4())
    url = f"/api/internal/sessions/{session_id}/{path_suffix}"

    missing = await client.post(url, json=payload)
    assert missing.status_code == 401
    assert missing.json() == {"detail": "invalid internal token"}
    assert missing.headers["www-authenticate"] == "X-Internal-Token"

    wrong = await client.post(
        url,
        headers={"X-Internal-Token": "wrong-secret"},
        json=payload,
    )
    assert wrong.status_code == 401
    assert wrong.json() == {"detail": "invalid internal token"}


@pytest.mark.asyncio
async def test_internal_token_is_case_insensitive_and_reaches_not_found(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        f"/api/internal/sessions/{uuid.uuid4()}/finish",
        headers={"x-internal-token": "test-internal-token-0123456789abcdef"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "session not found"}


@pytest.mark.asyncio
async def test_turn_append_idempotency_ordering_and_scope(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    first_session = await _create_session(client)
    second_session = await _create_session(client)
    first_id = first_session["session_id"]
    second_id = second_session["session_id"]

    created = await client.post(
        f"/api/internal/sessions/{first_id}/turns",
        headers=internal_headers,
        json=_turn_payload("turn-1", text="Hello Margaret. Take your time."),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["session_id"] == first_id
    assert body["sequence"] == 1
    assert body["client_turn_id"] == "turn-1"
    assert body["speaker"] == "student"
    assert body["approach"] == "respectful"
    assert body["text"] == "Hello Margaret. Take your time."

    repeated = await client.post(
        f"/api/internal/sessions/{first_id}/turns",
        headers=internal_headers,
        json=_turn_payload("turn-1", text="Hello Margaret. Take your time."),
    )
    assert repeated.status_code == 200
    assert repeated.json() == body

    changed_text = await client.post(
        f"/api/internal/sessions/{first_id}/turns",
        headers=internal_headers,
        json=_turn_payload("turn-1", text="Different words."),
    )
    assert changed_text.status_code == 409
    assert changed_text.json() == {"detail": "client_turn_id already used with different content"}

    changed_approach = await client.post(
        f"/api/internal/sessions/{first_id}/turns",
        headers=internal_headers,
        json=_turn_payload(
            "turn-1",
            text="Hello Margaret. Take your time.",
            approach="rushed",
        ),
    )
    assert changed_approach.status_code == 409

    second_turn = await client.post(
        f"/api/internal/sessions/{first_id}/turns",
        headers=internal_headers,
        json=_turn_payload(
            "turn-2",
            speaker="margaret",
            text="That's kind of you.",
            approach=None,
        ),
    )
    assert second_turn.status_code == 201
    assert second_turn.json()["sequence"] == 2
    assert second_turn.json()["approach"] is None

    scoped = await client.post(
        f"/api/internal/sessions/{second_id}/turns",
        headers=internal_headers,
        json=_turn_payload("turn-1", text="A separate session."),
    )
    assert scoped.status_code == 201
    assert scoped.json()["sequence"] == 1

    detail = (await client.get(f"/api/sessions/{first_id}")).json()
    assert [turn["client_turn_id"] for turn in detail["transcript"]] == ["turn-1", "turn-2"]
    assert [turn["sequence"] for turn in detail["transcript"]] == [1, 2]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        _turn_payload("t1", approach=None),
        _turn_payload("t1", speaker="margaret", approach="respectful"),
        _turn_payload("t1", speaker="coach", approach="respectful"),
        _turn_payload("t1", text="   "),
        _turn_payload("t1", speaker="robot", approach=None),
        _turn_payload("t1", approach="rude"),
        {"client_turn_id": "   ", "speaker": "student", "text": "Hello", "approach": "neutral"},
        {"client_turn_id": "x" * 101, "speaker": "student", "text": "Hello", "approach": "neutral"},
    ],
)
async def test_turn_append_rejects_invalid_role_and_payload_shapes(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    payload: dict[str, Any],
) -> None:
    session_id = (await _create_session(client))["session_id"]

    response = await client.post(
        f"/api/internal/sessions/{session_id}/turns",
        headers=internal_headers,
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_turn_append_enforces_configured_character_limit(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    settings: Any,
) -> None:
    session_id = (await _create_session(client))["session_id"]

    accepted = await client.post(
        f"/api/internal/sessions/{session_id}/turns",
        headers=internal_headers,
        json=_turn_payload("t-long", text="a" * settings.max_turn_chars),
    )
    assert accepted.status_code == 201

    rejected = await client.post(
        f"/api/internal/sessions/{session_id}/turns",
        headers=internal_headers,
        json=_turn_payload("t-too-long", text="a" * (settings.max_turn_chars + 1)),
    )
    assert rejected.status_code == 422
    assert rejected.json() == {"detail": f"text exceeds {settings.max_turn_chars} characters"}


@pytest.mark.asyncio
async def test_concurrent_turn_appends_get_distinct_sequences(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    session_id = (await _create_session(client))["session_id"]

    responses = await asyncio.gather(
        *[
            client.post(
                f"/api/internal/sessions/{session_id}/turns",
                headers=internal_headers,
                json=_turn_payload(f"concurrent-{index}", text=f"Turn number {index}."),
            )
            for index in range(6)
        ]
    )

    assert all(response.status_code == 201 for response in responses)
    assert sorted(response.json()["sequence"] for response in responses) == [1, 2, 3, 4, 5, 6]
    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert [turn["sequence"] for turn in detail["transcript"]] == [1, 2, 3, 4, 5, 6]


@pytest.mark.asyncio
async def test_state_snapshot_append_is_idempotent_and_ordered(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    session_id = (await _create_session(client))["session_id"]
    state = reduce_student_turn(
        ConversationState(),
        "Take your time. What would make you feel more comfortable?",
    ).state
    state_payload = state.model_dump(mode="json")

    created = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": state_payload, "client_snapshot_id": "snap-1"},
    )
    assert created.status_code == 201
    snapshot = created.json()
    assert snapshot["session_id"] == session_id
    assert snapshot["sequence"] == 1
    assert snapshot["client_snapshot_id"] == "snap-1"
    assert snapshot["state"] == state_payload

    repeated = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": state_payload, "client_snapshot_id": "snap-1"},
    )
    assert repeated.status_code == 200
    assert repeated.json() == snapshot

    changed = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={
            "state": ConversationState(trust=4).model_dump(mode="json"),
            "client_snapshot_id": "snap-1",
        },
    )
    assert changed.status_code == 409
    assert changed.json() == {"detail": "client_snapshot_id already used with different state"}

    without_id = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": state_payload},
    )
    assert without_id.status_code == 201
    assert without_id.json()["sequence"] == 2
    assert without_id.json()["client_snapshot_id"] is None

    latest = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": ConversationState(trust=4).model_dump(mode="json")},
    )
    assert latest.status_code == 201
    assert latest.json()["sequence"] == 3

    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["state"]["trust"] == 4
    assert detail["state"]["student_turns"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"state": {"mode": "robot"}},
        {"state": {"approach": "rude"}},
        {"state": {"consent_stage": "maybe"}},
        {"state": ConversationState().model_dump(mode="json"), "client_snapshot_id": "x" * 101},
    ],
)
async def test_state_snapshot_rejects_invalid_states(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    payload: dict[str, Any],
) -> None:
    session_id = (await _create_session(client))["session_id"]

    response = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_distress_snapshot_marks_support_and_survives_a_later_snapshot(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    session_id = (await _create_session(client))["session_id"]
    distress = reduce_student_turn(ConversationState(), "I'm having a panic attack.").state
    assert distress.is_out_of_character is True
    assert distress.support_required is True

    first = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": distress.model_dump(mode="json"), "client_snapshot_id": "distress"},
    )
    assert first.status_code == 201
    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["support_required"] is True
    assert detail["state"]["mode"] == Mode.OUT_OF_CHARACTER.value

    later = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": ConversationState().model_dump(mode="json")},
    )
    assert later.status_code == 201

    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["support_required"] is True
    assert detail["state"]["mode"] == Mode.IN_CHARACTER.value

    finished = await client.post(f"/api/sessions/{session_id}/finish")
    assert finished.status_code == 200
    report = finished.json()["feedback"]
    assert report["support_required"] is True
    assert report["headline"] == "Your wellbeing comes first."


@pytest.mark.asyncio
async def test_finished_session_rejects_more_turns_and_snapshots(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    session_id = (await _create_session(client))["session_id"]

    finished = await client.post(
        f"/api/internal/sessions/{session_id}/finish",
        headers=internal_headers,
    )
    assert finished.status_code == 200
    detail = (await client.get(f"/api/sessions/{session_id}")).json()
    assert detail["status"] == "ended"
    assert detail["finish_reason"] == "agent_finished"

    turn = await client.post(
        f"/api/internal/sessions/{session_id}/turns",
        headers=internal_headers,
        json=_turn_payload("after-finish"),
    )
    assert turn.status_code == 409
    assert turn.json() == {"detail": "session has ended"}

    state = await client.post(
        f"/api/internal/sessions/{session_id}/state",
        headers=internal_headers,
        json={"state": ConversationState().model_dump(mode="json")},
    )
    assert state.status_code == 409
    assert state.json() == {"detail": "session has ended"}


@pytest.mark.asyncio
async def test_internal_finish_is_idempotent_and_accepts_a_reason(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session_id = (await _create_session(client))["session_id"]

    first = await client.post(
        f"/api/internal/sessions/{session_id}/finish",
        headers=internal_headers,
        json={"reason": "coach_mode_complete"},
    )
    assert first.status_code == 200
    body = first.json()
    assert body["source"] == "fallback"
    assert body["feedback"]["support_required"] is False

    repeated = await client.post(
        f"/api/internal/sessions/{session_id}/finish",
        headers=internal_headers,
        json={"reason": "ignored_second_reason"},
    )
    assert repeated.status_code == 200
    assert repeated.json() == body

    public_repeat = await client.post(f"/api/sessions/{session_id}/finish")
    assert public_repeat.status_code == 200
    assert public_repeat.json() == body

    async with session_factory() as db:
        from app.db import SessionRow

        row = await db.scalar(select(SessionRow).where(SessionRow.id == uuid.UUID(session_id)))
        assert row is not None
        assert row.finish_reason == "coach_mode_complete"


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["", "   ", "x" * 41])
async def test_finish_reason_validation(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
    reason: str,
) -> None:
    session_id = (await _create_session(client))["session_id"]

    response = await client.post(
        f"/api/internal/sessions/{session_id}/finish",
        headers=internal_headers,
        json={"reason": reason},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_unknown_session_and_malformed_ids_are_rejected(
    client: httpx.AsyncClient,
    internal_headers: dict[str, str],
) -> None:
    unknown = await client.post(
        f"/api/internal/sessions/{uuid.uuid4()}/turns",
        headers=internal_headers,
        json=_turn_payload("t1"),
    )
    assert unknown.status_code == 404
    malformed = await client.post(
        "/api/internal/sessions/not-a-uuid/turns",
        headers=internal_headers,
        json=_turn_payload("t1"),
    )
    assert malformed.status_code == 422
