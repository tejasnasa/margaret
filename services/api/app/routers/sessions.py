"""Public session, token, detail and debrief routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from margaret_core.config import Settings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import FeedbackRow, SessionRow, TurnRow, get_db
from app.lifecycle import (
    FeedbackGenerator,
    feedback_response,
    finish_locked_session,
    resolve_state,
)
from app.livekit_tokens import mint_join_token
from app.schemas import (
    FeedbackResponse,
    FinishRequest,
    JoinResponse,
    LiveKitTokenRequest,
    LiveKitTokenResponse,
    SessionCreateRequest,
    SessionDetailResponse,
    TokenRequest,
    TurnResponse,
)
from app.security import check_rate_limit

router = APIRouter(prefix="/api", tags=["sessions"])

_NOT_FOUND = "session not found"


def _join_response(session: SessionRow, settings: Settings) -> JoinResponse:
    token, expires_at = mint_join_token(
        settings,
        room_name=session.room_name,
        participant_identity=session.participant_identity,
        session_id=session.id,
    )
    return JoinResponse(
        session_id=session.id,
        scenario=session.scenario,
        room_name=session.room_name,
        participant_identity=session.participant_identity,
        livekit_url=settings.public_livekit_url,
        token=token,
        expires_at=expires_at,
        status=session.status,
        has_live_voice=settings.has_openrouter_key,
    )


@router.post(
    "/sessions",
    response_model=JoinResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    request: Request,
    payload: SessionCreateRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> JoinResponse:
    check_rate_limit(request, "sessions")
    settings: Settings = request.app.state.settings
    scenario = payload.scenario if payload is not None else "margaret_shower"
    session = SessionRow(
        id=uuid.uuid4(),
        scenario=scenario,
        room_name=f"margaret-{uuid.uuid4().hex}",
        participant_identity=f"student-{uuid.uuid4().hex}",
        status="active",
        support_required=False,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return _join_response(session, settings)


@router.post("/token", response_model=JoinResponse)
async def issue_token(
    payload: TokenRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JoinResponse:
    check_rate_limit(request, "tokens")
    settings: Settings = request.app.state.settings
    session = await db.get(SessionRow, payload.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    if session.status == "ended":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="session has ended")
    return _join_response(session, settings)


@router.post("/livekit/token", response_model=LiveKitTokenResponse)
async def issue_livekit_token(
    request: Request,
    session_id: uuid.UUID = Query(...),
    payload: LiveKitTokenRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> LiveKitTokenResponse:
    """Mint a join token in the standard shape expected by LiveKit TokenSource."""
    check_rate_limit(request, "tokens")
    settings: Settings = request.app.state.settings
    session = await db.get(SessionRow, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    if session.status == "ended":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="session has ended")
    if payload is not None and payload.room_name and payload.room_name != session.room_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="room name does not match session",
        )
    token, _ = mint_join_token(
        settings,
        room_name=session.room_name,
        participant_identity=session.participant_identity,
        session_id=session.id,
    )
    return LiveKitTokenResponse(
        server_url=settings.public_livekit_url,
        participant_token=token,
    )


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    session = await db.get(SessionRow, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)

    turns_result = await db.execute(
        select(TurnRow).where(TurnRow.session_id == session_id).order_by(TurnRow.sequence.asc())
    )
    transcript = [TurnResponse.model_validate(row) for row in turns_result.scalars()]
    state = await resolve_state(db, session_id)
    feedback_id = await db.scalar(
        select(FeedbackRow.id).where(FeedbackRow.session_id == session_id).limit(1)
    )
    status_value = "ended" if session.status == "ended" else "active"
    return SessionDetailResponse(
        session_id=session.id,
        scenario=session.scenario,
        status=status_value,
        created_at=session.created_at,
        ended_at=session.ended_at,
        finish_reason=session.finish_reason,
        support_required=session.support_required,
        state=state,
        transcript=transcript,
        feedback_available=feedback_id is not None,
    )


@router.get("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
async def get_feedback(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    session = await db.get(SessionRow, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    feedback = await db.scalar(select(FeedbackRow).where(FeedbackRow.session_id == session_id))
    if feedback is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="feedback not ready")
    return feedback_response(feedback)


@router.post("/sessions/{session_id}/finish", response_model=FeedbackResponse)
async def finish_session(
    session_id: uuid.UUID,
    request: Request,
    payload: FinishRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    settings: Settings = request.app.state.settings
    feedback_generator: FeedbackGenerator = request.app.state.feedback_generator
    session = await db.scalar(
        select(SessionRow).where(SessionRow.id == session_id).with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    reason = payload.reason if payload is not None else "student_ended"
    feedback, _ = await finish_locked_session(
        db,
        session=session,
        settings=settings,
        feedback_generator=feedback_generator,
        reason=reason,
    )
    return feedback_response(feedback)
