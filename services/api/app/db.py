"""SQLAlchemy models and session dependency for the Margaret API."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from fastapi import Request
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SessionRow(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'ended')", name="ck_sessions_status"),
        CheckConstraint(
            "(status = 'ended' AND ended_at IS NOT NULL) OR "
            "(status = 'active' AND ended_at IS NULL)",
            name="ck_sessions_status_ended_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario: Mapped[str] = mapped_column(
        String(40), nullable=False, default="margaret_shower", server_default="margaret_shower"
    )
    room_name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    participant_identity: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active", server_default="active"
    )
    finish_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    support_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TurnRow(Base):
    __tablename__ = "turns"
    __table_args__ = (
        UniqueConstraint("session_id", "sequence", name="uq_turns_session_sequence"),
        UniqueConstraint("session_id", "client_turn_id", name="uq_turns_session_client_turn_id"),
        CheckConstraint("sequence > 0", name="ck_turns_sequence_positive"),
        CheckConstraint("char_length(text) > 0", name="ck_turns_text_not_blank"),
        CheckConstraint("speaker IN ('student', 'margaret', 'coach')", name="ck_turns_speaker"),
        CheckConstraint(
            "approach IS NULL OR approach IN ('neutral', 'respectful', 'rushed', 'forceful')",
            name="ck_turns_approach",
        ),
        CheckConstraint(
            "(speaker = 'student' AND approach IS NOT NULL) OR "
            "(speaker <> 'student' AND approach IS NULL)",
            name="ck_turns_role_approach",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    client_turn_id: Mapped[str] = mapped_column(String(100), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    approach: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class StateSnapshotRow(Base):
    __tablename__ = "state_snapshots"
    __table_args__ = (
        UniqueConstraint("session_id", "sequence", name="uq_state_snapshots_session_sequence"),
        UniqueConstraint(
            "session_id",
            "client_snapshot_id",
            name="uq_state_snapshots_session_client_id",
        ),
        CheckConstraint("sequence > 0", name="ck_state_snapshots_sequence_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    client_snapshot_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FeedbackRow(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("session_id", name="uq_feedback_session_id"),
        CheckConstraint("source IN ('llm', 'fallback')", name="ck_feedback_source"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    report: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield one database session per request."""
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session
