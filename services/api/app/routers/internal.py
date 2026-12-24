"""Agent-only routes protected by the shared internal token."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from margaret_core.config import Settings
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionRow, StateSnapshotRow, TurnRow, get_db
from app.lifecycle import FeedbackGenerator, feedback_response, finish_locked_session
from app.schemas import (
    FeedbackResponse,
    FinishRequest,
    StateAppendRequest,
    StateSnapshotResponse,
    TurnAppendRequest,
    TurnResponse,
)
from app.security import verify_internal_token

router = APIRouter(
    prefix="/api/internal",
    tags=["internal"],
    dependencies=[Depends(verify_internal_token)],
)

_NOT_FOUND = "session not found"


async def _locked_session(db: AsyncSession, session_id: uuid.UUID) -> SessionRow:
    session = await db.scalar(
        select(SessionRow).where(SessionRow.id == session_id).with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    return session


def _ensure_active(session: SessionRow) -> None:
    if session.status == "ended":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="session has ended")


@router.post(
    "/sessions/{session_id}/turns",
    response_model=TurnResponse,
    status_code=status.HTTP_201_CREATED,
)
async def append_turn(
    session_id: uuid.UUID,
    payload: TurnAppendRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TurnResponse:
    settings: Settings = request.app.state.settings
    if len(payload.text) > settings.max_turn_chars:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"text exceeds {settings.max_turn_chars} characters",
        )

    session = await _locked_session(db, session_id)
    _ensure_active(session)

    existing = await db.scalar(
        select(TurnRow).where(
            TurnRow.session_id == session_id,
            TurnRow.client_turn_id == payload.client_turn_id,
        )
    )
    if existing is not None:
        same = (
            existing.speaker == payload.speaker.value
            and existing.text == payload.text
            and existing.approach == (payload.approach.value if payload.approach else None)
        )
        if not same:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="client_turn_id already used with different content",
            )
        response.status_code = status.HTTP_200_OK
        return TurnResponse.model_validate(existing)

    max_sequence = await db.scalar(
        select(func.coalesce(func.max(TurnRow.sequence), 0)).where(TurnRow.session_id == session_id)
    )
    row = TurnRow(
        id=uuid.uuid4(),
        session_id=session_id,
        client_turn_id=payload.client_turn_id,
        sequence=int(max_sequence or 0) + 1,
        speaker=payload.speaker.value,
        text=payload.text,
        approach=payload.approach.value if payload.approach else None,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return TurnResponse.model_validate(row)


@router.post(
    "/sessions/{session_id}/state",
    response_model=StateSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
async def append_state(
    session_id: uuid.UUID,
    payload: StateAppendRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> StateSnapshotResponse:
    session = await _locked_session(db, session_id)
    _ensure_active(session)
    state_payload = payload.state.model_dump(mode="json")

    if payload.client_snapshot_id is not None:
        existing = await db.scalar(
            select(StateSnapshotRow).where(
                StateSnapshotRow.session_id == session_id,
                StateSnapshotRow.client_snapshot_id == payload.client_snapshot_id,
            )
        )
        if existing is not None:
            if existing.state != state_payload:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="client_snapshot_id already used with different state",
                )
            response.status_code = status.HTTP_200_OK
            return StateSnapshotResponse.model_validate(existing)

    max_sequence = await db.scalar(
        select(func.coalesce(func.max(StateSnapshotRow.sequence), 0)).where(
            StateSnapshotRow.session_id == session_id
        )
    )
    row = StateSnapshotRow(
        id=uuid.uuid4(),
        session_id=session_id,
        sequence=int(max_sequence or 0) + 1,
        state=state_payload,
        client_snapshot_id=payload.client_snapshot_id,
    )
    db.add(row)
    session.support_required = bool(session.support_required or payload.state.support_required)
    await db.commit()
    await db.refresh(row)
    return StateSnapshotResponse.model_validate(row)


@router.post("/sessions/{session_id}/finish", response_model=FeedbackResponse)
async def internal_finish_session(
    session_id: uuid.UUID,
    request: Request,
    payload: FinishRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    settings: Settings = request.app.state.settings
    feedback_generator: FeedbackGenerator = request.app.state.feedback_generator
    session = await _locked_session(db, session_id)
    reason = payload.reason if payload is not None else "agent_finished"
    feedback, _ = await finish_locked_session(
        db,
        session=session,
        settings=settings,
        feedback_generator=feedback_generator,
        reason=reason,
    )
    return feedback_response(feedback)
