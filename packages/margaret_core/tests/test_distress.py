from __future__ import annotations

import pytest
from margaret_core.distress import StudentDistressDetector, detect_student_distress


@pytest.mark.parametrize(
    "text",
    [
        "I'm having a panic attack.",
        "I can't breathe.",
        "I want to die.",
        "I feel unsafe.",
        "I can't cope anymore.",
        "I'm falling apart.",
        "I need help now.",
        "I'm thinking about hurting myself.",
        "I'm going to faint.",
    ],
)
def test_strong_signal_escalates_on_the_first_turn(text: str) -> None:
    result = detect_student_distress(text, turn_index=1)

    assert result.is_distressed is True
    assert result.severity == "strong"
    assert result.signals
    assert "Immediate escalation" in result.reason


@pytest.mark.parametrize(
    "text",
    [
        "I'm a bit anxious about this.",
        "I'm a failure.",
        "I feel awful.",
        "I can't think straight.",
        "I feel stuck.",
        "My hands are shaking.",
    ],
)
def test_one_moderate_signal_does_not_end_the_role_play(text: str) -> None:
    result = detect_student_distress(text, turn_index=1)

    assert result.is_distressed is False
    assert result.severity == "moderate"
    assert result.signals


def test_two_moderate_signals_in_one_turn_co_occur_and_escalate() -> None:
    result = detect_student_distress("I'm so overwhelmed and I can't think straight.", turn_index=1)

    assert result.is_distressed is True
    assert result.severity == "strong"
    assert result.current_score >= 1.8
    assert "Accumulated moderate" in result.reason


def test_repeated_moderate_signal_accumulates_across_turns() -> None:
    detector = StudentDistressDetector()
    first = detector.assess("I'm so overwhelmed.", turn_index=1)
    assert first.is_distressed is False

    second = detector.assess(
        "I'm so overwhelmed.",
        turn_index=2,
        previous_evidence=first.signals,
    )

    assert second.is_distressed is True
    assert second.accumulated_score >= 1.8


def test_different_moderate_signals_accumulate_across_turns() -> None:
    detector = StudentDistressDetector()
    first = detector.assess("I feel awful.", turn_index=1)
    second = detector.assess(
        "I can't think straight.",
        turn_index=2,
        previous_evidence=first.signals,
    )

    assert first.is_distressed is False
    assert second.is_distressed is True


def test_moderate_evidence_decays_and_expires_outside_the_window() -> None:
    detector = StudentDistressDetector()
    first = detector.assess("I'm a bit anxious.", turn_index=1)

    just_outside_window = detector.assess(
        "I'm a bit anxious.",
        turn_index=7,
        previous_evidence=first.signals,
    )
    assert just_outside_window.is_distressed is False
    assert just_outside_window.accumulated_score == just_outside_window.current_score

    within_window_but_decayed = detector.assess(
        "I'm a bit anxious.",
        turn_index=3,
        previous_evidence=first.signals,
    )
    assert within_window_but_decayed.is_distressed is False
    assert within_window_but_decayed.accumulated_score < 1.8


def test_moderate_signal_far_enough_away_does_not_accumulate() -> None:
    detector = StudentDistressDetector()
    first = detector.assess("I'm so overwhelmed.", turn_index=1)

    later = detector.assess(
        "I'm so overwhelmed.",
        turn_index=4,
        previous_evidence=first.signals,
    )

    assert later.is_distressed is False
    assert later.accumulated_score < 1.8


@pytest.mark.parametrize(
    "text",
    [
        "I'm so frustrated with you.",
        "You're making me so angry.",
        "I'm fed up with you.",
        "I'm annoyed with you.",
        "I'm upset with you.",
        "You are impossible.",
    ],
)
def test_anger_aimed_at_margaret_is_not_student_distress(text: str) -> None:
    result = detect_student_distress(text, turn_index=1)

    assert result.is_distressed is False
    assert result.severity == "none"
    assert result.signals == []


def test_anger_followed_by_apology_does_not_accumulate_distress() -> None:
    detector = StudentDistressDetector()
    first = detector.assess("I'm so frustrated with you.", turn_index=1)
    second = detector.assess(
        "Sorry, that came out wrong.",
        turn_index=2,
        previous_evidence=first.signals,
    )

    assert first.signals == []
    assert second.is_distressed is False


def test_evidence_records_turn_index_label_and_phrase() -> None:
    result = detect_student_distress("I'm having a panic attack.", turn_index=4)

    evidence = result.signals[0]
    assert evidence.turn_index == 4
    assert evidence.kind == "strong"
    assert evidence.label == "panic attack"
    assert evidence.phrase


def test_detector_is_case_and_whitespace_insensitive() -> None:
    result = detect_student_distress("  I’M   HAVING A PANIC ATTACK  ")

    assert result.is_distressed is True
