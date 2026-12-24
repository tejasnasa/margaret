"""Session finish flow shared by public and internal routes."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime

from margaret_core.config import Settings
from margaret_core.models import (
    Approach,
    ConversationState,
    FeedbackReport,
    Mode,
    Moment,
    Speaker,
    TranscriptTurn,
)
from margaret_core.state import reduce_student_turn
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import FeedbackRow, SessionRow, StateSnapshotRow, TurnRow
from app.llm import GeneratedFeedback, fallback_feedback
from app.schemas import FeedbackResponse

logger = logging.getLogger("margaret.sessions")

FeedbackGenerator = Callable[
    [ConversationState, Sequence[TranscriptTurn], Settings],
    Awaitable[GeneratedFeedback],
]


async def load_snapshot_state(db: AsyncSession, session_id: object) -> ConversationState | None:
    result = await db.execute(
        select(StateSnapshotRow)
        .where(StateSnapshotRow.session_id == session_id)
        .order_by(StateSnapshotRow.sequence.desc())
        .limit(1)
    )
    snapshot = result.scalar_one_or_none()
    if snapshot is None:
        return None
    return ConversationState.model_validate(snapshot.state)


async def load_transcript(db: AsyncSession, session_id: object) -> list[TranscriptTurn]:
    result = await db.execute(
        select(TurnRow).where(TurnRow.session_id == session_id).order_by(TurnRow.sequence.asc())
    )
    turns: list[TranscriptTurn] = []
    for row in result.scalars():
        turns.append(
            TranscriptTurn(
                speaker=Speaker(row.speaker),
                text=row.text,
                approach=Approach(row.approach) if row.approach else None,
            )
        )
    return turns


async def resolve_state(db: AsyncSession, session_id: object) -> ConversationState:
    """Load the latest snapshot, or replay student turns if none was saved."""
    snapshot_state = await load_snapshot_state(db, session_id)
    if snapshot_state is not None:
        return snapshot_state

    state = ConversationState()
    transcript = await load_transcript(db, session_id)
    for turn in transcript:
        if turn.speaker is Speaker.STUDENT:
            state = reduce_student_turn(state, turn.text).state
    return state


def _normalised_quote(text: str) -> str:
    return " ".join(text.replace("…", " ").split()).lower()


def _grounded_moments(
    report: FeedbackReport,
    fallback: FeedbackReport,
    transcript: list[TranscriptTurn],
) -> list[Moment]:
    transcript_text = " \n ".join(_normalised_quote(turn.text) for turn in transcript)

    def grounded(moment: Moment) -> bool:
        quote = _normalised_quote(moment.quote)
        return bool(quote) and quote in transcript_text

    valid = [moment for moment in report.moments if grounded(moment)]
    if len(valid) >= 2:
        return valid[:3]
    if fallback.moments:
        return fallback.moments[:3]
    return valid


def normalise_report(
    report: FeedbackReport,
    *,
    support_required: bool,
    fallback: FeedbackReport,
    transcript: list[TranscriptTurn],
) -> FeedbackReport:
    """Keep LLM output aligned with safety state, scores and grounded quotes."""
    updates: dict[str, object] = {}

    if support_required:
        updates["communication"] = report.communication.model_copy(
            update={"score": max(3, report.communication.score)}
        )
        updates["consent"] = report.consent.model_copy(
            update={"score": max(3, report.consent.score)}
        )
        updates["dignity"] = report.dignity.model_copy(
            update={"score": max(3, report.dignity.score)}
        )
        if not report.support_required:
            updates["headline"] = fallback.headline
            updates["summary"] = fallback.summary
        updates["support_required"] = True
        updates["trainer_note"] = report.trainer_note or fallback.trainer_note
    else:
        if report.support_required:
            updates["headline"] = fallback.headline
            updates["summary"] = fallback.summary
        updates["support_required"] = False
        updates["trainer_note"] = None

    updates["moments"] = _grounded_moments(report, fallback, transcript)
    return report.model_copy(update=updates)


async def finish_locked_session(
    db: AsyncSession,
    *,
    session: SessionRow,
    settings: Settings,
    feedback_generator: FeedbackGenerator,
    reason: str,
) -> tuple[FeedbackRow, bool]:
    """Finish a row already locked with ``SELECT ... FOR UPDATE``.

    Returns ``(feedback_row, created)`` and is idempotent: an existing feedback
    row is returned untouched.
    """
    existing = await db.scalar(select(FeedbackRow).where(FeedbackRow.session_id == session.id))
    if existing is not None:
        return existing, False

    transcript = await load_transcript(db, session.id)
    state = await resolve_state(db, session.id)
    support = state.support_required or state.is_out_of_character or session.support_required
    if support and not state.is_out_of_character:
        state = state.model_copy(
            deep=True,
            update={
                "mode": Mode.OUT_OF_CHARACTER,
                "support_triggered_turn": state.support_triggered_turn
                or max(state.student_turns, 1),
            },
        )
    fallback = fallback_feedback(state, transcript, settings)

    try:
        generated = await feedback_generator(state, transcript, settings)
        if not isinstance(generated, GeneratedFeedback):
            raise TypeError("feedback generator returned an unexpected value")
    except Exception:
        logger.warning(
            "Feedback generator failed for session %s; using rubric fallback.",
            session.id,
            exc_info=True,
        )
        generated = fallback

    report = normalise_report(
        generated.report,
        support_required=support,
        fallback=fallback.report,
        transcript=transcript,
    )

    now = datetime.now(UTC)
    if session.status != "ended" or session.ended_at is None:
        session.status = "ended"
        session.ended_at = now
        session.finish_reason = reason.strip()[:40] or "student_ended"
    session.support_required = bool(session.support_required or support)

    feedback_row = FeedbackRow(
        session_id=session.id,
        report=report.model_dump(mode="json"),
        source=generated.source,
        model=generated.model if generated.source == "llm" else None,
        prompt_tokens=max(0, generated.prompt_tokens),
        completion_tokens=max(0, generated.completion_tokens),
    )
    db.add(feedback_row)
    await db.commit()
    await db.refresh(feedback_row)
    await db.refresh(session)
    return feedback_row, True


def feedback_response(row: FeedbackRow) -> FeedbackResponse:
    source = row.source if row.source in {"llm", "fallback"} else "fallback"
    return FeedbackResponse(
        session_id=row.session_id,
        feedback=FeedbackReport.model_validate(row.report),
        source=source,
        model=row.model,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        created_at=row.created_at,
    )
