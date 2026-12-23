from __future__ import annotations

import pytest
from margaret_core.directives import build_turn_directive
from margaret_core.models import (
    Approach,
    ConsentStage,
    ConversationState,
    MemoryLedger,
    Mode,
)
from margaret_core.persona import (
    OPENING_LINE,
    build_out_of_character_reply,
    build_system_prompt,
)


def _state(approach: Approach, **overrides: object) -> ConversationState:
    data: dict[str, object] = {
        "approach": approach,
        "approach_history": [approach],
        "trust": 1 if approach is Approach.RESPECTFUL else 0,
        "student_turns": 1,
    }
    data.update(overrides)
    return ConversationState.model_validate(data)


def test_approach_guidance_is_distinct_for_each_approach() -> None:
    respectful = build_turn_directive(_state(Approach.RESPECTFUL), Approach.RESPECTFUL)
    rushed = build_turn_directive(_state(Approach.RUSHED), Approach.RUSHED)
    forceful = build_turn_directive(_state(Approach.FORCEFUL), Approach.FORCEFUL)
    neutral = build_turn_directive(_state(Approach.NEUTRAL), Approach.NEUTRAL)

    assert "feel a little safer" in respectful
    assert "flustered" in rushed and "slow down" in rushed
    assert "cornered" in forceful and "do not reward coercion" in forceful.lower()
    assert "at face value" in neutral
    assert len({respectful, rushed, forceful, neutral}) == 4


def test_directive_names_state_without_exposing_it_to_the_student() -> None:
    state = _state(
        Approach.RESPECTFUL,
        trust=3,
        consent_stage=ConsentStage.EXPLORING,
        student_turns=4,
    )

    directive = build_turn_directive(state, Approach.RESPECTFUL)

    assert "never spoken aloud" in directive
    assert "Student's latest approach: respectful." in directive
    assert "Trust: 3/5" in directive
    assert "Consent stage: exploring." in directive
    assert "Student turns so far: 4." in directive
    assert "Do not mention this note" in directive


def test_directive_carries_memory_and_forbids_inventing_details() -> None:
    empty = build_turn_directive(_state(Approach.NEUTRAL), Approach.NEUTRAL)
    populated = build_turn_directive(
        _state(
            Approach.NEUTRAL,
            student_facts=MemoryLedger(
                name="Sam",
                role="nursing student",
                offers=["get a warm towel"],
            ),
        ),
        Approach.NEUTRAL,
    )

    assert "No personal details have been shared yet." in empty
    assert "Do not invent personal details" in empty
    assert "Student's name: Sam." in populated
    assert "nursing student" in populated
    assert "get a warm towel" in populated
    assert "Never list the facts back" in populated


def test_directive_warns_after_earlier_pressure_and_notices_respectful_streak() -> None:
    recovering = _state(
        Approach.RESPECTFUL,
        trust=-1,
        approach_history=[Approach.FORCEFUL, Approach.FORCEFUL, Approach.RESPECTFUL],
    )
    warm = _state(
        Approach.RESPECTFUL,
        trust=3,
        approach_history=[
            Approach.RESPECTFUL,
            Approach.RESPECTFUL,
            Approach.RESPECTFUL,
            Approach.RESPECTFUL,
        ],
    )

    recovering_directive = build_turn_directive(recovering, Approach.RESPECTFUL)
    warm_directive = build_turn_directive(warm, Approach.RESPECTFUL)

    assert "pressured you earlier" in recovering_directive
    assert "several turns" in warm_directive
    assert recovering_directive != warm_directive


def test_repeated_force_directive_escalates_the_boundary() -> None:
    first = _state(
        Approach.FORCEFUL,
        approach_history=[Approach.FORCEFUL],
    )
    repeated = _state(
        Approach.FORCEFUL,
        trust=-2,
        approach_history=[Approach.FORCEFUL, Approach.FORCEFUL],
    )

    first_directive = build_turn_directive(first, Approach.FORCEFUL)
    repeated_directive = build_turn_directive(repeated, Approach.FORCEFUL)

    assert "close to ending it" in repeated_directive
    assert "close to ending it" not in first_directive


def test_consent_stage_guidance_never_upgrades_a_small_step_to_a_shower() -> None:
    directive = build_turn_directive(
        _state(
            Approach.RESPECTFUL,
            trust=3,
            consent_stage=ConsentStage.SMALL_STEP_AGREED,
        ),
        Approach.RESPECTFUL,
    )

    assert "Stay with that exact step only" in directive
    assert "do not upgrade it to a shower" in directive


def test_consent_stage_guidance_keeps_consent_revocable_after_agreement() -> None:
    directive = build_turn_directive(
        _state(
            Approach.RESPECTFUL,
            trust=4,
            consent_stage=ConsentStage.SHOWER_AGREED,
        ),
        Approach.RESPECTFUL,
    )

    assert "consent can still be withdrawn or paused" in directive


def test_out_of_character_directive_forbids_role_play() -> None:
    state = ConversationState(
        mode=Mode.OUT_OF_CHARACTER,
        support_triggered_turn=2,
        support_required=True,
    )

    directive = build_turn_directive(state, Approach.FORCEFUL)

    assert directive.startswith("[Coach mode — do not role-play]")
    assert "Do not speak as Margaret" in directive
    assert "do not return to the scenario" in directive


def test_system_prompt_contains_character_memory_and_boundaries() -> None:
    prompt = build_system_prompt()

    for expected in (
        "Margaret Ellis",
        "82-year-old",
        "Willow House",
        "Arthur",
        "Claire",
        "blue cardigan",
        "radio",
        "frightened of falling",
        "You never pretend to remember",
        "You never agree to a shower just because you are asked once",
        "A \"no\" or a request for more time is allowed to stand",
        "Never break the fourth wall",
        "Do not give clinical, diagnostic, medication or legal advice",
        "no markdown",
    ):
        assert expected in prompt
    assert 'a "no"' in prompt.lower()


def test_opening_line_is_in_character() -> None:
    assert "Margaret" in OPENING_LINE
    assert "kettle" in OPENING_LINE


@pytest.mark.parametrize("already_supported", [False, True])
def test_out_of_character_reply_always_names_trainer_and_contact(
    already_supported: bool,
) -> None:
    reply = build_out_of_character_reply(
        "Dr Priya Shah",
        "practice line, extension 240",
        already_supported=already_supported,
    )

    assert "Dr Priya Shah" in reply
    assert "practice line, extension 240" in reply
    assert "emergency services" in reply
    assert "crisis line" in reply
    assert "shower" not in reply.lower()


def test_first_coach_reply_explicitly_steps_out_of_role() -> None:
    reply = build_out_of_character_reply("Dr Priya Shah", "extension 240")

    assert "step out of the role-play" in reply
    assert "speaking as your practice coach" in reply
    assert "not as Margaret" in reply
    assert "You don't have to finish" in reply


def test_repeat_coach_reply_stays_out_of_role_without_reprising() -> None:
    reply = build_out_of_character_reply(
        "Dr Priya Shah",
        "extension 240",
        already_supported=True,
    )

    assert "Let's stay out of the role-play" in reply
    assert "not as Margaret" not in reply
    assert "Dr Priya Shah" in reply


def test_out_of_character_reply_has_safe_defaults_for_blank_values() -> None:
    reply = build_out_of_character_reply("", None)

    assert "your course trainer" in reply
    assert "your course handbook" in reply
