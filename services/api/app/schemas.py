"""Request and response models for the API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from margaret_core.models import (
    Approach,
    ConversationState,
    FeedbackReport,
    Speaker,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SessionCreateRequest(BaseModel):
    scenario: Literal["margaret_shower"] = "margaret_shower"


class TokenRequest(BaseModel):
    session_id: uuid.UUID


class LiveKitTokenRequest(BaseModel):
    """Subset of LiveKit's TokenSourceRequest accepted by the endpoint."""

    model_config = ConfigDict(extra="ignore")

    room_name: str | None = None
    participant_name: str | None = None
    participant_identity: str | None = None
    participant_metadata: str | None = None
    participant_attributes: dict[str, str] = Field(default_factory=dict)
    room_config: dict[str, Any] | None = None


class LiveKitTokenResponse(BaseModel):
    """Response shape consumed by LiveKit's TokenSource.endpoint."""

    server_url: str
    participant_token: str


class JoinResponse(BaseModel):
    session_id: uuid.UUID
    scenario: str
    room_name: str
    participant_identity: str
    livekit_url: str
    token: str
    expires_at: datetime
    status: str
    demo_available: bool = True
    has_live_voice: bool


class FinishRequest(BaseModel):
    reason: str = Field(default="student_ended", min_length=1, max_length=40)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class TurnAppendRequest(BaseModel):
    client_turn_id: str = Field(min_length=1, max_length=100)
    speaker: Speaker
    text: str = Field(min_length=1, max_length=20_000)
    approach: Approach | None = None

    @field_validator("client_turn_id")
    @classmethod
    def _strip_client_turn_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("client_turn_id must not be blank")
        return cleaned

    @field_validator("text")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value

    @model_validator(mode="after")
    def _check_role_constraints(self) -> TurnAppendRequest:
        if self.speaker is Speaker.STUDENT and self.approach is None:
            raise ValueError("student turns require an approach label")
        if self.speaker is not Speaker.STUDENT and self.approach is not None:
            raise ValueError("only student turns may carry an approach label")
        return self


class TurnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    client_turn_id: str
    sequence: int
    speaker: Speaker
    text: str
    approach: Approach | None
    created_at: datetime


class StateAppendRequest(BaseModel):
    state: ConversationState
    client_snapshot_id: str | None = Field(default=None, max_length=100)

    @field_validator("client_snapshot_id")
    @classmethod
    def _normalise_snapshot_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StateSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    sequence: int
    state: ConversationState
    client_snapshot_id: str | None
    created_at: datetime


class FeedbackResponse(BaseModel):
    session_id: uuid.UUID
    feedback: FeedbackReport
    source: Literal["llm", "fallback"]
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    created_at: datetime


class SessionDetailResponse(BaseModel):
    session_id: uuid.UUID
    scenario: str
    status: Literal["active", "ended"]
    created_at: datetime
    ended_at: datetime | None
    finish_reason: str | None
    support_required: bool
    state: ConversationState
    transcript: list[TurnResponse]
    feedback_available: bool
