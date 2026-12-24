"""Deterministic conversation state, turn plans and room-data payloads."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from margaret_core.config import Settings
from margaret_core.directives import build_turn_directive
from margaret_core.models import (
    Approach,
    ConversationState,
    MemoryLedger,
    Speaker,
    TranscriptTurn,
)
from margaret_core.persona import OPENING_LINE, build_out_of_character_reply
from margaret_core.state import reduce_student_turn

STATE_TOPIC = "margaret.state"

_END_PRACTICE = re.compile(
    r"\b(?:end|stop|finish|quit|leave)\s+(?:the\s+|this\s+)?(?:practice|session|role[- ]?play)\b"
    r"|\b(?:i(?:'m| am)\s+(?:finished|done)|i(?:'ve| have)\s+finished|"
    r"that(?:'s| is)\s+all|i\s+want\s+to\s+stop)(?:\s+(?:now|here|then))?\s*(?:[.!?,]|$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StudentTurnPlan:
    """Everything the voice loop needs to do for one completed student turn."""

    kind: Literal["respond", "end"]
    text: str
    approach: Approach | None
    client_turn_id: str | None
    client_snapshot_id: str | None
    directive: str | None
    coach_reply: str | None
    support_started: bool


@dataclass(frozen=True)
class RecordedTurn:
    """A transcript turn with a stable idempotency key for persistence."""

    client_turn_id: str
    turn: TranscriptTurn


class PracticeConversation:
    """Pure state-machine wrapper around the shared policy core.

    The class owns no audio or network resources, so conversation behavior can be
    tested turn by turn with the same state reducer used by the API.
    """

    def __init__(self, settings: Settings, session_id: str) -> None:
        self.settings = settings
        self.session_id = session_id
        self.state = ConversationState()
        self.transcript: list[TranscriptTurn] = []
        self._opening_record: RecordedTurn | None = None
        self._last_agent_turn_id: str | None = None

    def start_opening(self) -> RecordedTurn:
        """Record the scripted opening line once for persistence."""
        if self._opening_record is not None:
            return self._opening_record
        turn = TranscriptTurn(speaker=Speaker.MARGARET, text=OPENING_LINE)
        self.transcript.append(turn)
        record = RecordedTurn(client_turn_id=f"{self.session_id}-opening", turn=turn)
        self._opening_record = record
        return record

    @staticmethod
    def is_end_request(text: str) -> bool:
        return bool(_END_PRACTICE.search(text))

    def process_student_turn(self, text: str) -> StudentTurnPlan:
        cleaned = " ".join(text.split())
        if not cleaned:
            raise ValueError("student text must not be blank")

        if self.is_end_request(cleaned):
            return StudentTurnPlan(
                kind="end",
                text=cleaned,
                approach=None,
                client_turn_id=None,
                client_snapshot_id=None,
                directive=None,
                coach_reply=None,
                support_started=False,
            )

        was_out_of_character = self.state.is_out_of_character
        analysis = reduce_student_turn(self.state, cleaned)
        updated = analysis.state
        self.state = updated
        self.transcript.append(
            TranscriptTurn(
                speaker=Speaker.STUDENT,
                text=cleaned,
                approach=analysis.classification.approach,
            )
        )

        client_turn_id = f"{self.session_id}-turn-{updated.student_turns}"
        snapshot_id = f"{self.session_id}-snap-{updated.student_turns}"

        if updated.is_out_of_character:
            coach_reply = build_out_of_character_reply(
                self.settings.trainer_name,
                self.settings.trainer_contact,
                already_supported=was_out_of_character,
            )
            return StudentTurnPlan(
                kind="respond",
                text=cleaned,
                approach=analysis.classification.approach,
                client_turn_id=client_turn_id,
                client_snapshot_id=snapshot_id,
                directive=None,
                coach_reply=coach_reply,
                support_started=not was_out_of_character,
            )

        directive = build_turn_directive(updated, analysis.classification.approach)
        return StudentTurnPlan(
            kind="respond",
            text=cleaned,
            approach=analysis.classification.approach,
            client_turn_id=client_turn_id,
            client_snapshot_id=snapshot_id,
            directive=directive,
            coach_reply=None,
            support_started=False,
        )

    def record_agent_turn(self, speaker: Speaker, text: str) -> RecordedTurn | None:
        cleaned = text.strip()
        if not cleaned:
            return None
        client_turn_id = f"{self.session_id}-reply-{self.state.student_turns}"
        if client_turn_id == self._last_agent_turn_id:
            # A replayed generation for the same student turn remains idempotent.
            return None
        self._last_agent_turn_id = client_turn_id
        turn = TranscriptTurn(speaker=speaker, text=cleaned)
        self.transcript.append(turn)
        return RecordedTurn(client_turn_id=client_turn_id, turn=turn)


def build_state_message(state: ConversationState, session_id: str) -> dict[str, Any]:
    """Build the public room-data message consumed by the practice lens."""
    return {
        "type": STATE_TOPIC,
        "version": 1,
        "session_id": session_id,
        "mode": state.mode.value,
        "in_character": not state.is_out_of_character,
        "approach": state.approach.value,
        "trust": state.trust,
        "trust_label": state.trust_label(),
        "consent_stage": state.consent_stage.value,
        "student_turns": state.student_turns,
        "support_required": state.support_required,
        "memory_chips": _memory_chips(state.student_facts),
    }


def _memory_chips(ledger: MemoryLedger) -> list[str]:
    chips: list[str] = []
    if ledger.name:
        chips.append(f"Name: {ledger.name}")
    if ledger.role:
        chips.append(f"Role: {ledger.role}")
    chips.extend(f"Prefers: {item}" for item in ledger.preferences)
    chips.extend(f"Offered: {item}" for item in ledger.offers)
    chips.extend(f"Committed: {item}" for item in ledger.commitments)
    return chips[:8]
