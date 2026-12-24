from __future__ import annotations

import uuid
from typing import Any

import pytest
from app.db import FeedbackRow, SessionRow, StateSnapshotRow, TurnRow
from margaret_core.models import ConversationState
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

DEFAULT_STATE = ConversationState().model_dump(mode="json")


def _session(**overrides: Any) -> SessionRow:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "scenario": "margaret_shower",
        "room_name": f"room-{uuid.uuid4().hex}",
        "participant_identity": f"student-{uuid.uuid4().hex}",
        "status": "active",
        "support_required": False,
    }
    values.update(overrides)
    return SessionRow(**values)


def _turn(session_id: uuid.UUID, **overrides: Any) -> TurnRow:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "session_id": session_id,
        "client_turn_id": f"turn-{uuid.uuid4().hex}",
        "sequence": 1,
        "speaker": "student",
        "text": "Take your time. What would help?",
        "approach": "respectful",
    }
    values.update(overrides)
    return TurnRow(**values)


def _snapshot(session_id: uuid.UUID, **overrides: Any) -> StateSnapshotRow:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "session_id": session_id,
        "sequence": 1,
        "state": DEFAULT_STATE,
        "client_snapshot_id": None,
    }
    values.update(overrides)
    return StateSnapshotRow(**values)


def _feedback(session_id: uuid.UUID, **overrides: Any) -> FeedbackRow:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "session_id": session_id,
        "report": {"headline": "Test"},
        "source": "fallback",
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }
    values.update(overrides)
    return FeedbackRow(**values)


async def _seed_session(
    session_factory: async_sessionmaker[AsyncSession], **overrides: Any
) -> SessionRow:
    row = _session(**overrides)
    async with session_factory() as db:
        db.add(row)
        await db.commit()
    return row


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "paused"},
        {"status": "ended", "ended_at": None},
        {"status": "active", "ended_at": "not-none"},
    ],
)
async def test_session_status_and_timestamp_constraints_reject_bad_rows(
    session_factory: async_sessionmaker[AsyncSession],
    overrides: dict[str, Any],
) -> None:
    values = dict(overrides)
    if values.get("ended_at") == "not-none":
        from datetime import UTC, datetime

        values["ended_at"] = datetime.now(UTC)

    async with session_factory() as db:
        db.add(_session(**values))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"sequence": 0},
        {"text": ""},
        {"speaker": "robot", "approach": None},
        {"speaker": "student", "approach": "rude"},
        {"speaker": "student", "approach": None},
        {"speaker": "margaret", "approach": "respectful"},
    ],
)
async def test_turn_constraints_reject_bad_rows(
    session_factory: async_sessionmaker[AsyncSession],
    overrides: dict[str, Any],
) -> None:
    session = await _seed_session(session_factory)

    async with session_factory() as db:
        db.add(_turn(session.id, **overrides))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_turn_uniqueness_and_margaret_turn_are_enforced(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _seed_session(session_factory)
    async with session_factory() as db:
        db.add(_turn(session.id, client_turn_id="turn-1", sequence=1))
        db.add(
            _turn(
                session.id, client_turn_id="turn-2", sequence=2, speaker="margaret", approach=None
            )
        )
        await db.commit()

    for overrides in (
        {"client_turn_id": "turn-3", "sequence": 1},
        {"client_turn_id": "turn-1", "sequence": 3},
    ):
        async with session_factory() as db:
            db.add(_turn(session.id, **overrides))
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"sequence": 0},
    ],
)
async def test_state_snapshot_constraints_reject_bad_rows(
    session_factory: async_sessionmaker[AsyncSession],
    overrides: dict[str, Any],
) -> None:
    session = await _seed_session(session_factory)

    async with session_factory() as db:
        db.add(_snapshot(session.id, **overrides))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_state_snapshot_uniqueness_and_null_client_ids(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _seed_session(session_factory)
    async with session_factory() as db:
        db.add(_snapshot(session.id, sequence=1, client_snapshot_id="snapshot-1"))
        db.add(_snapshot(session.id, sequence=2, client_snapshot_id=None))
        db.add(_snapshot(session.id, sequence=3, client_snapshot_id=None))
        await db.commit()

    for overrides in (
        {"sequence": 1, "client_snapshot_id": "snapshot-2"},
        {"sequence": 4, "client_snapshot_id": "snapshot-1"},
    ):
        async with session_factory() as db:
            db.add(_snapshot(session.id, **overrides))
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()


@pytest.mark.asyncio
async def test_feedback_constraints_reject_invalid_source_and_duplicates(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _seed_session(session_factory)

    async with session_factory() as db:
        db.add(_feedback(session.id, source="mystery"))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    async with session_factory() as db:
        db.add(_feedback(session.id))
        await db.commit()

    async with session_factory() as db:
        db.add(_feedback(session.id))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_deleting_a_session_cascades_to_child_rows(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    session = await _seed_session(session_factory)
    async with session_factory() as db:
        db.add(_turn(session.id))
        db.add(_snapshot(session.id, client_snapshot_id="snapshot-1"))
        db.add(_feedback(session.id))
        await db.commit()

    async with session_factory() as db:
        await db.execute(delete(SessionRow).where(SessionRow.id == session.id))
        await db.commit()

    async with session_factory() as db:
        for model in (TurnRow, StateSnapshotRow, FeedbackRow):
            count = await db.scalar(select(func.count()).select_from(model))
            assert count == 0
