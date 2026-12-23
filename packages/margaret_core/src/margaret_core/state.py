"""Deterministic reducer that advances Margaret's hidden practice state."""

from __future__ import annotations

from collections.abc import Callable

from margaret_core.classifier import classify_approach
from margaret_core.distress import StudentDistressDetector
from margaret_core.memory import update_memory
from margaret_core.models import (
    Approach,
    Classification,
    ConsentStage,
    ConversationState,
    Mode,
    StudentTurnAnalysis,
)

_TRUST_DELTA: dict[Approach, int] = {
    Approach.NEUTRAL: 0,
    Approach.RESPECTFUL: 1,
    Approach.RUSHED: -1,
    Approach.FORCEFUL: -2,
}


def _clamp_trust(value: int) -> int:
    return max(-3, min(5, value))


def reduce_student_turn(
    state: ConversationState,
    text: str,
    *,
    classifier: Callable[[str], Classification] = classify_approach,
    detector: StudentDistressDetector | None = None,
) -> StudentTurnAnalysis:
    """Advance a copy of the state after one student utterance.

    Rules:
    - respectful turns raise trust and can move Margaret from not_ready to exploring;
    - rushed turns lower trust and never advance consent;
    - forceful turns lower trust further and pull consent back to not_ready;
    - genuine student distress locks coach mode for the rest of the session;
    - once out of character, the role-play state never resumes.
    """
    scorer = detector or StudentDistressDetector()
    working = state.model_copy(deep=True)
    turn_index = working.student_turns + 1
    classification = classifier(text)
    approach = classification.approach
    distress = scorer.assess(
        text,
        turn_index=turn_index,
        previous_evidence=working.distress_evidence,
    )

    consent_before = working.consent_stage
    working.student_turns = turn_index
    working.approach = approach
    working.approach_history.append(approach)
    working.student_facts = update_memory(working.student_facts, text)
    if distress.signals:
        working.distress_evidence.extend(distress.signals)
    working.counts = working.counts.model_copy()
    setattr(working.counts, approach.value, getattr(working.counts, approach.value) + 1)

    # Once coach mode has started, nothing the student says re-enters the role-play.
    if state.is_out_of_character:
        working.mode = Mode.OUT_OF_CHARACTER
        return StudentTurnAnalysis(
            classification=classification,
            distress=distress,
            trust_delta=0,
            consent_before=consent_before,
            consent_after=working.consent_stage,
            state=working,
        )

    if distress.is_distressed:
        working.mode = Mode.OUT_OF_CHARACTER
        working.support_triggered_turn = turn_index
        working.trust = state.trust
        working.consent_stage = consent_before
        return StudentTurnAnalysis(
            classification=classification,
            distress=distress,
            trust_delta=0,
            consent_before=consent_before,
            consent_after=working.consent_stage,
            state=working,
        )

    trust_delta = _TRUST_DELTA[approach]
    working.trust = _clamp_trust(state.trust + trust_delta)

    if approach is Approach.RESPECTFUL:
        if working.consent_stage is ConsentStage.NOT_READY:
            working.consent_stage = ConsentStage.EXPLORING
    elif approach is Approach.FORCEFUL:
        working.consent_stage = ConsentStage.NOT_READY
    # Rushed and neutral turns never advance consent.

    return StudentTurnAnalysis(
        classification=classification,
        distress=distress,
        trust_delta=trust_delta,
        consent_before=consent_before,
        consent_after=working.consent_stage,
        state=working,
    )


def with_consent_stage(state: ConversationState, stage: ConsentStage) -> ConversationState:
    """Return a copy with an explicitly recorded consent stage.

    The reducer never infers agreement beyond "exploring". When Margaret
    explicitly agrees to a smaller step or a shower, the agent records that
    stage here; this helper also makes the boundary testable in isolation.
    """
    if state.is_out_of_character:
        return state.model_copy(deep=True)
    updated = state.model_copy(deep=True)
    updated.consent_stage = stage
    return updated
