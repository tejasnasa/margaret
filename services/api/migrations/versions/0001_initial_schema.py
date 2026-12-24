"""create sessions, turns, state snapshots and feedback

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "scenario",
            sa.String(length=40),
            nullable=False,
            server_default="margaret_shower",
        ),
        sa.Column("room_name", sa.String(length=120), nullable=False),
        sa.Column("participant_identity", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("finish_reason", sa.String(length=40), nullable=True),
        sa.Column(
            "support_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_sessions"),
        sa.UniqueConstraint("room_name", name="uq_sessions_room_name"),
        sa.UniqueConstraint("participant_identity", name="uq_sessions_participant_identity"),
        sa.CheckConstraint("status IN ('active', 'ended')", name="ck_sessions_status"),
        sa.CheckConstraint(
            "(status = 'ended' AND ended_at IS NOT NULL) OR "
            "(status = 'active' AND ended_at IS NULL)",
            name="ck_sessions_status_ended_at",
        ),
    )

    op.create_table(
        "turns",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("client_turn_id", sa.String(length=100), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("approach", sa.String(length=16), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_turns_session_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_turns"),
        sa.UniqueConstraint("session_id", "sequence", name="uq_turns_session_sequence"),
        sa.UniqueConstraint(
            "session_id", "client_turn_id", name="uq_turns_session_client_turn_id"
        ),
        sa.CheckConstraint("sequence > 0", name="ck_turns_sequence_positive"),
        sa.CheckConstraint("char_length(text) > 0", name="ck_turns_text_not_blank"),
        sa.CheckConstraint(
            "speaker IN ('student', 'margaret', 'coach')", name="ck_turns_speaker"
        ),
        sa.CheckConstraint(
            "approach IS NULL OR approach IN ('neutral', 'respectful', 'rushed', 'forceful')",
            name="ck_turns_approach",
        ),
        sa.CheckConstraint(
            "(speaker = 'student' AND approach IS NOT NULL) OR "
            "(speaker <> 'student' AND approach IS NULL)",
            name="ck_turns_role_approach",
        ),
    )

    op.create_table(
        "state_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("state", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("client_snapshot_id", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_state_snapshots_session_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_state_snapshots"),
        sa.UniqueConstraint(
            "session_id", "sequence", name="uq_state_snapshots_session_sequence"
        ),
        sa.UniqueConstraint(
            "session_id",
            "client_snapshot_id",
            name="uq_state_snapshots_session_client_id",
        ),
        sa.CheckConstraint(
            "sequence > 0", name="ck_state_snapshots_sequence_positive"
        ),
    )

    op.create_table(
        "feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column(
            "prompt_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "completion_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_feedback_session_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_feedback"),
        sa.UniqueConstraint("session_id", name="uq_feedback_session_id"),
        sa.CheckConstraint("source IN ('llm', 'fallback')", name="ck_feedback_source"),
    )


def downgrade() -> None:
    op.drop_table("feedback")
    op.drop_table("state_snapshots")
    op.drop_table("turns")
    op.drop_table("sessions")
