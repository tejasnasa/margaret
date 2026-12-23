"""Typed conversation models shared by the policy core, API and voice worker."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Approach(StrEnum):
    """How the student is approaching Margaret in a given turn."""

    NEUTRAL = "neutral"
    RESPECTFUL = "respectful"
    RUSHED = "rushed"
    FORCEFUL = "forceful"


class Mode(StrEnum):
    """Whether Margaret is role-playing or has stepped out to support the student."""

    IN_CHARACTER = "in_character"
    OUT_OF_CHARACTER = "out_of_character"


class ConsentStage(StrEnum):
    """Where the role-play currently sits on Margaret's willingness to consider a shower."""

    NOT_READY = "not_ready"
    EXPLORING = "exploring"
    SMALL_STEP_AGREED = "small_step_agreed"
    SHOWER_AGREED = "shower_agreed"


class Speaker(StrEnum):
    STUDENT = "student"
    MARGARET = "margaret"
    COACH = "coach"


class Classification(BaseModel):
    """Explainable result of scoring a student utterance."""

    approach: Approach
    scores: dict[Approach, float]
    signals: list[str]
    rationale: str


class DistressEvidence(BaseModel):
    """One observed distress signal attached to a turn."""

    turn_index: int
    kind: str
    label: str
    phrase: str
    weight: float


class DistressAssessment(BaseModel):
    """Result of the deterministic student-distress detector."""

    is_distressed: bool
    severity: str
    current_score: float
    accumulated_score: float
    signals: list[DistressEvidence]
    reason: str


class MemoryLedger(BaseModel):
    """Synthetic details the student has shared, kept for callbacks and debriefs."""

    name: str | None = None
    role: str | None = None
    offers: list[str] = Field(default_factory=list)
    commitments: list[str] = Field(default_factory=list)
    preferences: list[str] = Field(default_factory=list)

    def is_empty(self) -> bool:
        return not any(
            [
                self.name,
                self.role,
                self.offers,
                self.commitments,
                self.preferences,
            ]
        )

    def summary_lines(self) -> list[str]:
        lines: list[str] = []
        if self.name:
            lines.append(f"Student's name: {self.name}.")
        if self.role:
            lines.append(f"Student's role: {self.role}.")
        if self.offers:
            lines.append("Things the student has offered: " + "; ".join(self.offers) + ".")
        if self.commitments:
            lines.append(
                "Things the student has promised or committed to: "
                + "; ".join(self.commitments)
                + "."
            )
        if self.preferences:
            lines.append("Student preferences they have stated: " + "; ".join(self.preferences) + ".")
        return lines


class TurnCounts(BaseModel):
    """How many student turns fell into each approach category."""

    neutral: int = 0
    respectful: int = 0
    rushed: int = 0
    forceful: int = 0


class ConversationState(BaseModel):
    """Deterministic practice state maintained alongside the LLM chat history."""

    model_config = ConfigDict(use_enum_values=False)

    mode: Mode = Mode.IN_CHARACTER
    approach: Approach = Approach.NEUTRAL
    trust: int = 0
    student_turns: int = 0
    counts: TurnCounts = Field(default_factory=TurnCounts)
    consent_stage: ConsentStage = ConsentStage.NOT_READY
    approach_history: list[Approach] = Field(default_factory=list)
    student_facts: MemoryLedger = Field(default_factory=MemoryLedger)
    distress_evidence: list[DistressEvidence] = Field(default_factory=list)
    support_triggered_turn: int | None = None

    @property
    def is_out_of_character(self) -> bool:
        return self.mode is Mode.OUT_OF_CHARACTER

    @property
    def support_required(self) -> bool:
        return self.support_triggered_turn is not None

    def trust_label(self) -> str:
        if self.trust <= -2:
            return "guarded and cornered"
        if self.trust == -1:
            return "a little wary"
        if self.trust == 0:
            return "polite but reserved"
        if self.trust <= 2:
            return "cautiously warming"
        if self.trust <= 4:
            return "more at ease"
        return "genuinely comfortable with you"

    def recent_approach_history(self, limit: int = 4) -> list[Approach]:
        return self.approach_history[-limit:]


class TranscriptTurn(BaseModel):
    """A persisted utterance in a practice session."""

    speaker: Speaker
    text: str
    approach: Approach | None = None


class StudentTurnAnalysis(BaseModel):
    """Everything derived from one student utterance."""

    classification: Classification
    distress: DistressAssessment
    trust_delta: int
    consent_before: ConsentStage
    consent_after: ConsentStage
    state: ConversationState


class DimensionFeedback(BaseModel):
    """One debrief dimension."""

    score: int = Field(ge=1, le=5)
    observation: str
    tip: str


class Moment(BaseModel):
    """A quoted moment from the conversation."""

    speaker: Speaker
    quote: str
    why: str


class FeedbackReport(BaseModel):
    """Short end-of-session debrief."""

    headline: str
    summary: str
    communication: DimensionFeedback
    consent: DimensionFeedback
    dignity: DimensionFeedback
    moments: list[Moment] = Field(default_factory=list, max_length=3)
    support_required: bool = False
    trainer_note: str | None = None
