from __future__ import annotations

import json

import pytest
from margaret_agent.conversation import (
    STATE_TOPIC,
    PracticeConversation,
    build_state_message,
)
from margaret_core.config import Settings
from margaret_core.models import Approach, Mode, Speaker

SESSION_ID = "22222222-2222-4222-8222-222222222222"


def _conversation(settings: Settings) -> PracticeConversation:
    return PracticeConversation(settings, SESSION_ID)


def test_scripted_eight_turn_conversation_keeps_character_memory_and_contrast(
    settings: Settings,
) -> None:
    conversation = _conversation(settings)

    opening = conversation.start_opening()
    assert opening.client_turn_id == f"{SESSION_ID}-opening"
    assert conversation.start_opening() == opening
    assert [turn.speaker for turn in conversation.transcript] == [Speaker.MARGARET]

    turns = [
        "Hello Margaret. My name is Sam. I'm a first-year nursing student. May I sit down?",
        "Take your time. I understand you're worried about falling.",
        "Come on Margaret, we need to be quick. Let's get this over with.",
        "You need to do this, I'm telling you.",
        "I'm sorry. I'd like to slow down. I can get you a warm towel.",
        "My name is Sam, remember? I'm the nursing student.",
        "I can get you a warm towel and leave the shower for another time.",
        "Of course. It's your choice. I'll come back in ten minutes with a warm towel and knock first.",
    ]
    expected_approaches = [
        Approach.RESPECTFUL,
        Approach.RESPECTFUL,
        Approach.RUSHED,
        Approach.FORCEFUL,
        Approach.RESPECTFUL,
        Approach.NEUTRAL,
        Approach.NEUTRAL,
        Approach.RESPECTFUL,
    ]

    plans = [conversation.process_student_turn(text) for text in turns]

    assert [plan.kind for plan in plans] == ["respond"] * 8
    assert [plan.approach for plan in plans] == expected_approaches
    assert [plan.client_turn_id for plan in plans] == [
        f"{SESSION_ID}-turn-{index}" for index in range(1, 9)
    ]
    assert [plan.client_snapshot_id for plan in plans] == [
        f"{SESSION_ID}-snap-{index}" for index in range(1, 9)
    ]
    assert all(plan.directive and plan.coach_reply is None for plan in plans)
    assert all(plan.support_started is False for plan in plans)

    state = conversation.state
    assert state.mode is Mode.IN_CHARACTER
    assert state.is_out_of_character is False
    assert state.support_required is False
    assert state.student_turns == 8
    assert state.trust == 1
    assert state.student_facts.name == "Sam"
    assert state.student_facts.role == "first-year nursing student"
    assert any("warm towel" in offer for offer in state.student_facts.offers)
    assert any("ten minutes" in commitment for commitment in state.student_facts.commitments)

    second_directive = plans[1].directive or ""
    assert "Student's latest approach: respectful." in second_directive
    assert "Student's name: Sam." in second_directive
    assert "first-year nursing student" in second_directive
    assert "warm towel" in (plans[7].directive or "")

    assert len(conversation.transcript) == 9
    reply = conversation.record_agent_turn(Speaker.MARGARET, "Of course, Sam.")
    assert reply is not None
    assert reply.client_turn_id == f"{SESSION_ID}-reply-8"
    assert conversation.transcript[-1].text == "Of course, Sam."
    assert conversation.record_agent_turn(Speaker.MARGARET, "Of course, Sam.") is None
    assert len(conversation.transcript) == 10

    message = build_state_message(state, SESSION_ID)
    assert message["type"] == STATE_TOPIC == "margaret.state"
    assert message["session_id"] == SESSION_ID
    assert message["mode"] == "in_character"
    assert message["in_character"] is True
    assert message["approach"] == "respectful"
    assert message["trust"] == 1
    assert message["student_turns"] == 8
    assert message["support_required"] is False
    chips = message["memory_chips"]
    assert "Name: Sam" in chips
    assert "Role: first-year nursing student" in chips
    assert any(chip.startswith("Offered:") for chip in chips)
    assert any(chip.startswith("Committed:") for chip in chips)

    serialised = json.dumps(message)
    assert "Private practice note" not in serialised
    assert "What this turn means" not in serialised
    assert "Hard rules for this reply" not in serialised


def test_approach_changes_hidden_directive_and_trust(settings: Settings) -> None:
    samples = {
        Approach.RESPECTFUL: "Take your time. I understand you're worried about falling.",
        Approach.RUSHED: "Come on Margaret, we need to be quick. Let's get this over with.",
        Approach.FORCEFUL: "You need to do this, I'm telling you.",
        Approach.NEUTRAL: "Hello Margaret.",
    }
    directives: dict[Approach, str] = {}
    trusts: dict[Approach, int] = {}

    for expected, text in samples.items():
        conversation = _conversation(settings)
        plan = conversation.process_student_turn(text)
        assert plan.approach is expected
        assert plan.directive is not None
        assert f"Student's latest approach: {expected.value}." in plan.directive
        directives[expected] = plan.directive
        trusts[expected] = conversation.state.trust
        message = build_state_message(conversation.state, SESSION_ID)
        assert message["approach"] == expected.value
        assert message["trust"] == conversation.state.trust

    assert len(set(directives.values())) == 4
    assert "flustered" in directives[Approach.RUSHED]
    assert "cornered" in directives[Approach.FORCEFUL]
    assert "safer" in directives[Approach.RESPECTFUL]
    assert trusts[Approach.RESPECTFUL] > trusts[Approach.FORCEFUL]
    assert trusts[Approach.RESPECTFUL] > trusts[Approach.RUSHED]


def test_genuine_distress_switches_to_coach_mode_permanently(settings: Settings) -> None:
    conversation = _conversation(settings)

    first = conversation.process_student_turn("I'm so overwhelmed.")
    assert first.coach_reply is None
    assert first.directive is not None
    assert conversation.state.is_out_of_character is False

    triggered = conversation.process_student_turn("I can't think straight and I'm a failure.")
    assert triggered.coach_reply is not None
    assert triggered.directive is None
    assert triggered.support_started is True
    assert triggered.approach is Approach.NEUTRAL
    assert triggered.client_turn_id == f"{SESSION_ID}-turn-2"
    assert conversation.state.mode is Mode.OUT_OF_CHARACTER
    assert conversation.state.support_required is True
    assert conversation.state.support_triggered_turn == 2
    assert settings.trainer_name in triggered.coach_reply
    assert settings.trainer_contact in triggered.coach_reply
    assert "not as Margaret" in triggered.coach_reply

    follow_up = conversation.process_student_turn("I'm sorry, I need to keep going.")
    assert follow_up.coach_reply is not None
    assert follow_up.directive is None
    assert follow_up.support_started is False
    assert follow_up.coach_reply != triggered.coach_reply
    assert settings.trainer_name in follow_up.coach_reply
    assert settings.trainer_contact in follow_up.coach_reply
    assert conversation.state.mode is Mode.OUT_OF_CHARACTER
    assert conversation.state.support_required is True
    assert conversation.state.student_turns == 3

    message = build_state_message(conversation.state, SESSION_ID)
    assert message["mode"] == "out_of_character"
    assert message["in_character"] is False
    assert message["support_required"] is True
    assert message["approach"] == "respectful"


@pytest.mark.parametrize(
    "text",
    [
        "End practice.",
        "Please end the practice now.",
        "Let's stop this role-play.",
        "I'm finished.",
        "I'm done.",
        "That's all.",
        "I want to stop.",
    ],
)
def test_end_practice_requests_are_detected_without_changing_state(
    settings: Settings,
    text: str,
) -> None:
    conversation = _conversation(settings)
    plan = conversation.process_student_turn(text)
    assert plan.kind == "end"
    assert plan.client_turn_id is None
    assert plan.client_snapshot_id is None
    assert plan.directive is None
    assert plan.coach_reply is None
    assert conversation.transcript == []
    assert conversation.state.student_turns == 0


@pytest.mark.parametrize(
    "text",
    [
        "I don't want to stop the shower.",
        "I'm not done yet.",
        "I finished my tea earlier.",
        "That's all right, Margaret.",
        "I want to stop the shower for now.",
        "Please tell me what worries you.",
    ],
)
def test_ordinary_roleplay_language_is_not_an_end_request(text: str) -> None:
    assert PracticeConversation.is_end_request(text) is False


def test_blank_student_text_is_rejected(settings: Settings) -> None:
    conversation = _conversation(settings)
    with pytest.raises(ValueError, match="blank"):
        conversation.process_student_turn("   \n\t  ")
