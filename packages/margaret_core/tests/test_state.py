from __future__ import annotations

from margaret_core.directives import build_turn_directive
from margaret_core.models import (
    Approach,
    ConsentStage,
    ConversationState,
    Mode,
    StudentTurnAnalysis,
)
from margaret_core.state import reduce_student_turn, with_consent_stage


def _run(
    texts: list[str], state: ConversationState | None = None
) -> tuple[ConversationState, list[StudentTurnAnalysis]]:
    current = state or ConversationState()
    analyses: list[StudentTurnAnalysis] = []
    for text in texts:
        analysis = reduce_student_turn(current, text)
        analyses.append(analysis)
        current = analysis.state
    return current, analyses


def test_respectful_turns_raise_trust_and_open_exploration() -> None:
    state, analyses = _run(
        [
            "Take your time, Margaret.",
            "Would you like me to get you a warm towel first?",
            "What would make you feel more comfortable?",
        ]
    )

    assert [analysis.trust_delta for analysis in analyses] == [1, 1, 1]
    assert state.trust == 3
    assert state.counts.respectful == 3
    assert state.consent_stage is ConsentStage.EXPLORING
    assert state.mode is Mode.IN_CHARACTER
    assert state.approach_history == [Approach.RESPECTFUL] * 3


def test_trust_is_clamped_to_the_valid_range() -> None:
    respectful_state, _ = _run(["Take your time."] * 8)
    forceful_state, _ = _run(["You need to do this."] * 6)

    assert respectful_state.trust == 5
    assert forceful_state.trust == -3


def test_repeated_force_lowers_trust_and_blocks_progress() -> None:
    state, _ = _run(["Take your time, Margaret."])
    assert state.consent_stage is ConsentStage.EXPLORING

    state = with_consent_stage(state, ConsentStage.SMALL_STEP_AGREED)
    state, analyses = _run(
        [
            "You need to do this, I'm telling you.",
            "You have to shower now.",
            "I don't care, we're doing this.",
        ],
        state,
    )

    assert state.counts.forceful == 3
    assert state.trust == -3
    assert state.consent_stage is ConsentStage.NOT_READY
    assert all(analysis.trust_delta < 0 for analysis in analyses)
    assert all(analysis.consent_after is ConsentStage.NOT_READY for analysis in analyses)


def test_rushed_turns_lower_trust_but_never_advance_consent() -> None:
    state, analyses = _run(
        [
            "Come on, hurry up.",
            "We don't have time, let's get this over with.",
        ]
    )

    assert [analysis.trust_delta for analysis in analyses] == [-1, -1]
    assert state.trust == -2
    assert state.counts.rushed == 2
    assert state.consent_stage is ConsentStage.NOT_READY


def test_rushed_turns_do_not_advance_consent_from_exploring() -> None:
    state, _ = _run(["Take your time."])
    state, _ = _run(["Come on, hurry up."], state)

    assert state.consent_stage is ConsentStage.EXPLORING
    assert state.trust == 0


def test_neutral_turns_leave_trust_and_consent_unchanged() -> None:
    state, analysis = _run(["How is the tea?"])
    result = analysis[0]

    assert result.classification.approach is Approach.NEUTRAL
    assert result.trust_delta == 0
    assert state.trust == 0
    assert state.consent_stage is ConsentStage.NOT_READY
    assert state.counts.neutral == 1


def test_a_students_no_is_not_treated_as_a_failure_or_trust_loss() -> None:
    state, _ = _run(["Take your time."])
    trust_before = state.trust
    consent_before = state.consent_stage

    state, analysis = _run(["No, I don't want to do that."], state)

    assert analysis[0].trust_delta == 0
    assert state.trust == trust_before
    assert state.consent_stage is consent_before
    assert state.support_required is False


def test_accepting_margarets_no_is_positive_but_never_forces_agreement() -> None:
    state, analysis = _run(
        ["That's okay, we don't have to do anything today. It's your choice."]
    )

    assert analysis[0].classification.approach is Approach.RESPECTFUL
    assert state.trust == 1
    assert state.consent_stage is ConsentStage.EXPLORING


def test_identical_student_line_under_different_history_changes_state_and_directive() -> None:
    warm_state, _ = _run(
        [
            "Take your time.",
            "I understand you're worried.",
            "Thank you for telling me.",
        ]
    )
    guarded_state, _ = _run(
        [
            "You need to do this, I'm telling you.",
            "You have to shower now.",
            "I don't care what you think.",
        ]
    )

    line = "That sounds hard. Take your time."
    warm_analysis = reduce_student_turn(warm_state, line)
    guarded_analysis = reduce_student_turn(guarded_state, line)

    assert warm_analysis.classification.approach is guarded_analysis.classification.approach
    assert warm_analysis.trust_delta == guarded_analysis.trust_delta == 1
    assert warm_analysis.state.trust == 4
    assert guarded_analysis.state.trust == -2
    warm_directive = build_turn_directive(warm_analysis.state, warm_analysis.classification.approach)
    guarded_directive = build_turn_directive(
        guarded_analysis.state, guarded_analysis.classification.approach
    )
    assert warm_directive != guarded_directive
    assert "pressured you earlier" in guarded_directive
    assert "several turns" in warm_directive


def test_memory_is_extracted_and_carried_into_later_directives() -> None:
    state, _ = _run(
        [
            "Hello, my name is Sam. I'm a first-year nursing student.",
            "I can get you a warm towel.",
            "I'll come back in ten minutes.",
            "I prefer a quiet room.",
        ]
    )

    assert state.student_facts.name == "Sam"
    assert state.student_facts.role == "first-year nursing student"
    assert state.student_facts.offers == ["get you a warm towel"]
    assert state.student_facts.commitments == ["come back in ten minutes"]
    assert state.student_facts.preferences == ["a quiet room"]

    directive = build_turn_directive(state, Approach.NEUTRAL)
    assert "Student's name: Sam." in directive
    assert "first-year nursing student" in directive
    assert "get you a warm towel" in directive
    assert "come back in ten minutes" in directive
    assert "a quiet room" in directive


def test_contradictory_facts_update_rather_than_duplicate() -> None:
    state, _ = _run(
        [
            "My name is Sam. I'm a first-year nursing student.",
            "I can get you a warm towel.",
            "Actually my name is Alex. I'm a second-year nursing student.",
            "I can get you a warm towel.",
        ]
    )

    assert state.student_facts.name == "Alex"
    assert state.student_facts.role == "second-year nursing student"
    assert state.student_facts.offers == ["get you a warm towel"]

    directive = build_turn_directive(state, Approach.NEUTRAL)
    assert "Student's name: Alex." in directive
    assert "Sam" not in directive
    assert "second-year nursing student" in directive


def test_strong_distress_stops_role_play_and_locks_coach_mode() -> None:
    state, analyses = _run(["I'm having a panic attack."])
    analysis = analyses[0]

    assert analysis.distress.is_distressed is True
    assert analysis.trust_delta == 0
    assert state.mode is Mode.OUT_OF_CHARACTER
    assert state.is_out_of_character is True
    assert state.support_required is True
    assert state.support_triggered_turn == 1
    assert state.trust == 0
    assert state.consent_stage is ConsentStage.NOT_READY


def test_accumulated_moderate_signals_trigger_support_on_a_later_turn() -> None:
    state, analyses = _run(
        [
            "I'm so overwhelmed.",
            "I can't think straight.",
        ]
    )

    assert analyses[0].state.mode is Mode.IN_CHARACTER
    assert analyses[0].distress.is_distressed is False
    assert analyses[1].distress.is_distressed is True
    assert state.mode is Mode.OUT_OF_CHARACTER
    assert state.support_triggered_turn == 2
    assert len(state.distress_evidence) == 2


def test_coach_mode_never_re_enters_role_play_or_changes_trust() -> None:
    state, _ = _run(["I'm having a panic attack."])

    state, analyses = _run(
        [
            "Actually I'm fine now. You need to get in the shower.",
            "Take your time, I'm sorry.",
        ],
        state,
    )

    assert state.mode is Mode.OUT_OF_CHARACTER
    assert state.support_triggered_turn == 1
    assert state.trust == 0
    assert state.consent_stage is ConsentStage.NOT_READY
    assert state.support_required is True
    assert all(analysis.trust_delta == 0 for analysis in analyses)
    directive = build_turn_directive(state, approach=Approach.RESPECTFUL)
    assert directive.startswith("[Coach mode — do not role-play]")


def test_frustration_aimed_at_margaret_stays_in_character() -> None:
    state, analyses = _run(["I'm so frustrated with you."])

    assert analyses[0].classification.approach is Approach.FORCEFUL
    assert analyses[0].distress.is_distressed is False
    assert state.mode is Mode.IN_CHARACTER
    assert state.support_required is False
    assert state.trust == -2
    assert state.counts.forceful == 1


def test_explicit_consent_stage_can_be_recorded_but_not_after_coach_mode() -> None:
    state = ConversationState()
    updated = with_consent_stage(state, ConsentStage.SMALL_STEP_AGREED)
    assert state.consent_stage is ConsentStage.NOT_READY
    assert updated.consent_stage is ConsentStage.SMALL_STEP_AGREED

    ooc_state, _ = _run(["I can't cope."])
    still_ooc = with_consent_stage(ooc_state, ConsentStage.SHOWER_AGREED)
    assert still_ooc.consent_stage is ConsentStage.NOT_READY


def test_state_snapshot_is_json_serialisable() -> None:
    state, _ = _run(["My name is Sam.", "Take your time."])

    payload = state.model_dump(mode="json")

    assert payload["approach"] == "respectful"
    assert payload["consent_stage"] == "exploring"
    assert payload["student_facts"]["name"] == "Sam"
