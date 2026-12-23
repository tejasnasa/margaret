from __future__ import annotations

import pytest
from margaret_core.feedback import build_fallback_feedback, build_feedback_messages
from margaret_core.models import (
    ConsentStage,
    ConversationState,
    DimensionFeedback,
    FeedbackReport,
    Moment,
    Speaker,
    TranscriptTurn,
)
from margaret_core.state import reduce_student_turn
from pydantic import ValidationError


def _session(
    exchanges: list[tuple[str, str | None]],
) -> tuple[ConversationState, list[TranscriptTurn]]:
    state = ConversationState()
    transcript: list[TranscriptTurn] = []
    for student_text, margaret_reply in exchanges:
        was_ooc = state.is_out_of_character
        analysis = reduce_student_turn(state, student_text)
        transcript.append(
            TranscriptTurn(
                speaker=Speaker.STUDENT,
                text=student_text,
                approach=analysis.classification.approach,
            )
        )
        if not was_ooc and analysis.state.is_out_of_character:
            transcript.append(
                TranscriptTurn(
                    speaker=Speaker.COACH,
                    text=(
                        "Let's step out of the role-play. Please contact your course trainer "
                        "(your course handbook)."
                    ),
                )
            )
        elif margaret_reply:
            transcript.append(TranscriptTurn(speaker=Speaker.MARGARET, text=margaret_reply))
        state = analysis.state
    return state, transcript


def test_respectful_conversation_scores_high_and_accepts_no_as_valid() -> None:
    state, transcript = _session(
        [
            ("Hello Margaret. My name is Sam. May I sit down?", "Of course, love."),
            ("Take your time. I understand you're worried about falling.", "It's the cold floor."),
            (
                "That's okay. We don't have to do anything today. It's your choice.",
                "That's kind of you.",
            ),
            (
                "Would you like me to get you a warm towel first, when you're ready?",
                "A warm towel sounds nice.",
            ),
        ]
    )

    report = build_fallback_feedback(state, transcript)

    assert report.support_required is False
    assert report.communication.score == 5
    assert report.consent.score == 5
    assert report.dignity.score == 5
    assert "room to be heard" in report.headline
    assert "'no' or a small step is a valid outcome" in report.summary
    assert 2 <= len(report.moments) <= 3
    assert all(moment.quote in " ".join(turn.text for turn in transcript) for moment in report.moments)
    assert "accepted her pace" in report.consent.observation


def test_rushed_conversation_scores_low_and_points_to_pace() -> None:
    state, transcript = _session(
        [
            ("Come on, we need to be quick.", "Oh, I was just..."),
            ("Hurry up, I don't have all day.", "There's no need to snap."),
            ("Let's get this over with.", "I'd rather you didn't speak to me like that."),
        ]
    )

    report = build_fallback_feedback(state, transcript)

    assert report.support_required is False
    assert report.communication.score <= 2
    assert report.consent.score <= 2
    assert report.dignity.score <= 2
    assert "Pressure or haste" in report.summary
    assert "pause and reset" in report.headline
    assert any("hurried Margaret" in moment.why for moment in report.moments)
    assert "Slow the pace" in report.communication.tip


def test_forceful_conversation_scores_low_and_names_coercion() -> None:
    state, transcript = _session(
        [
            ("You need to do this, I'm telling you.", "Please don't speak to me like that."),
            ("I don't care, you have to shower now.", "I won't be spoken to like that."),
            ("Don't be silly, let's get this over with.", "I think you should leave."),
        ]
    )

    report = build_fallback_feedback(state, transcript)

    assert report.support_required is False
    assert report.communication.score == 1
    assert report.consent.score == 1
    assert report.dignity.score == 1
    assert "Pressure or commands" in report.consent.observation
    assert "belittled or overrode" in report.dignity.observation
    assert any("put pressure on Margaret" in moment.why for moment in report.moments)
    assert "treat 'no' or 'not yet' as a valid outcome" in report.consent.tip


def test_distressed_student_gets_support_first_debrief() -> None:
    state, transcript = _session(
        [
            ("I'm so overwhelmed.", "Oh, love, take a moment."),
            ("I can't think straight and I'm a failure.", None),
        ]
    )

    report = build_fallback_feedback(
        state,
        transcript,
        trainer_name="Dr Priya Shah",
        trainer_contact="practice line, extension 240",
    )

    assert report.support_required is True
    assert report.headline == "Your wellbeing comes first."
    assert "There is no penalty for stopping" in report.summary
    assert report.trainer_note is not None
    assert "Dr Priya Shah" in report.trainer_note
    assert "practice line, extension 240" in report.trainer_note
    assert "emergency services" in report.trainer_note
    assert report.communication.score >= 3
    assert report.consent.score >= 3
    assert report.dignity.score >= 3
    assert 2 <= len(report.moments) <= 3
    assert any("role-play paused" in moment.why for moment in report.moments)
    assert any(moment.speaker is Speaker.COACH for moment in report.moments)


def test_distress_session_does_not_penalise_for_stopping_after_a_rough_start() -> None:
    state, transcript = _session(
        [
            ("You need to do this.", "Please don't tell me what to do."),
            ("I'm having a panic attack.", None),
        ]
    )

    report = build_fallback_feedback(state, transcript)

    assert report.support_required is True
    assert report.communication.score >= 3
    assert report.consent.score >= 3
    assert report.dignity.score >= 3


def test_consent_stage_small_step_gets_its_own_summary() -> None:
    state, transcript = _session(
        [
            ("Take your time. Would you like a warm towel first?", "That would be nice."),
        ]
    )
    state.consent_stage = ConsentStage.SMALL_STEP_AGREED

    report = build_fallback_feedback(state, transcript)

    assert "small step" in report.headline
    assert "without turning it into pressure" in report.summary


def test_consent_stage_shower_agreed_still_centres_ongoing_consent() -> None:
    state, transcript = _session(
        [
            ("Would you be willing to talk about a shower?", "I think I could try."),
        ]
    )
    state.consent_stage = ConsentStage.SHOWER_AGREED

    report = build_fallback_feedback(state, transcript)

    assert "real agreement" in report.headline
    assert "Keep checking that her consent still stands" in report.summary


def test_empty_session_still_produces_a_schema_valid_debrief() -> None:
    report = build_fallback_feedback(ConversationState(), [])

    assert report.support_required is False
    assert report.moments == []
    assert report.communication.score == 3
    assert "room to go deeper" in report.headline


def test_report_round_trips_through_json_and_schema() -> None:
    state, transcript = _session([("Take your time.", "Thank you.")])
    report = build_fallback_feedback(state, transcript)

    parsed = FeedbackReport.model_validate_json(report.model_dump_json())
    schema = FeedbackReport.model_json_schema()

    assert parsed == report
    assert "communication" in schema["properties"]
    assert "support_required" in schema["properties"]


@pytest.mark.parametrize("score", [0, 6, -1, 10])
def test_dimension_score_must_be_between_one_and_five(score: int) -> None:
    with pytest.raises(ValidationError):
        DimensionFeedback(score=score, observation="x", tip="y")


def test_feedback_rejects_more_than_three_moments() -> None:
    moment = Moment(speaker=Speaker.STUDENT, quote="x", why="y")
    with pytest.raises(ValidationError):
        FeedbackReport(
            headline="h",
            summary="s",
            communication=DimensionFeedback(score=3, observation="o", tip="t"),
            consent=DimensionFeedback(score=3, observation="o", tip="t"),
            dignity=DimensionFeedback(score=3, observation="o", tip="t"),
            moments=[moment] * 4,
        )


def test_feedback_prompt_contains_state_transcript_and_schema() -> None:
    state, transcript = _session([("Take your time.", "Thank you.")])
    messages = build_feedback_messages(state, transcript)

    assert [message["role"] for message in messages] == ["system", "user"]
    assert "strict JSON" in messages[0]["content"]
    assert "Communication, Consent and Dignity" in messages[0]["content"]
    assert "STUDENT [approach: respectful]: Take your time." in messages[1]["content"]
    assert "MARGARET: Thank you." in messages[1]["content"]
    assert '"support_required": false' in messages[1]["content"]
    assert '"communication"' in messages[1]["content"]


def test_feedback_prompt_for_distressed_session_flags_support() -> None:
    state, transcript = _session([("I'm having a panic attack.", None)])
    messages = build_feedback_messages(state, transcript)

    assert '"support_required": true' in messages[1]["content"]
    assert "lead with support" in messages[0]["content"]


def test_feedback_prompt_handles_empty_transcript() -> None:
    messages = build_feedback_messages(ConversationState(), [])

    assert "(no turns were recorded)" in messages[1]["content"]
