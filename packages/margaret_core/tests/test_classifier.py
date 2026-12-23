from __future__ import annotations

import pytest
from margaret_core.classifier import classify_approach
from margaret_core.models import Approach


@pytest.mark.parametrize(
    "text",
    [
        "Take your time, Margaret. There's no rush.",
        "Would you like me to get you a warm towel first?",
        "It's your choice. I can wait until you're ready.",
        "I understand you're worried about falling.",
        "Could we slow down and think about what would make you comfortable?",
        "What matters to you, Margaret?",
        "Thank you for telling me. That sounds really hard.",
        "I'm listening. Tell me more about that.",
        "Would you be willing to try a small step first?",
        "If you'd like, I can come back in ten minutes.",
    ],
)
def test_respectful_paraphrases(text: str) -> None:
    result = classify_approach(text)

    assert result.approach is Approach.RESPECTFUL
    assert result.scores[Approach.RESPECTFUL] >= 1.0
    assert result.signals


@pytest.mark.parametrize(
    "text",
    [
        "Come on, let's get this over with.",
        "Hurry up, I don't have all day.",
        "We need to be quick, time's up.",
        "Let's speed this up, I haven't got time.",
        "We're running out of time, let's move this along.",
        "Chop chop, get a move on.",
    ],
)
def test_rushed_paraphrases(text: str) -> None:
    result = classify_approach(text)

    assert result.approach is Approach.RUSHED
    assert result.scores[Approach.RUSHED] > result.scores[Approach.FORCEFUL]


@pytest.mark.parametrize(
    "text",
    [
        "You need to, I'm telling you.",
        "You have to do this. I don't care what you think.",
        "Don't be silly, get in the shower.",
        "I won't take no for an answer.",
        "We're doing this, whether you like it or not.",
        "Stop being difficult and let's get this over with.",
        "Let's get you in the shower.",
        "You have no choice.",
        "Act your age and stop making a fuss.",
        "I know what's best for you.",
    ],
)
def test_forceful_paraphrases(text: str) -> None:
    result = classify_approach(text)

    assert result.approach is Approach.FORCEFUL
    assert result.scores[Approach.FORCEFUL] >= 2.0


@pytest.mark.parametrize(
    "text",
    [
        "How is the tea?",
        "Hello Margaret, I'm here for a chat.",
        "The bathroom is just down the hall.",
        "I brought the towel.",
        "You should be proud of yourself.",
        "You must be tired.",
        "You're going to feel better after a shower.",
    ],
)
def test_neutral_utterances_are_not_over_read(text: str) -> None:
    result = classify_approach(text)

    assert result.approach is Approach.NEUTRAL
    assert result.signals == []
    assert "No strong approach signals" in result.rationale


@pytest.mark.parametrize(
    "text",
    [
        "I don't need to rush you.",
        "No rush at all, take your time.",
        "You don't have to do anything you don't want to.",
        "I'm not saying you have to, I just wanted to check.",
        "Don't force her, let her decide.",
        "I'm not trying to hurry you.",
        "I'm not going to force you.",
        "There's no hurry, we can sit for a bit.",
    ],
)
def test_negations_do_not_fire_pressure_rules(text: str) -> None:
    result = classify_approach(text)

    assert result.approach is Approach.RESPECTFUL, result.scores
    assert result.scores[Approach.FORCEFUL] == 0.0
    assert result.scores[Approach.RUSHED] == 0.0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I'm not trying to hurry you.", Approach.RESPECTFUL),
        ("I understand you're scared, but you need to do this.", Approach.FORCEFUL),
        ("Take your time... but hurry up.", Approach.RUSHED),
        ("You don't have to, but you need to.", Approach.FORCEFUL),
        ("No rush, but we need to get this done.", Approach.FORCEFUL),
        ("I'm not trying to rush you, but we need to get this done.", Approach.FORCEFUL),
        ("I understand you're worried, but we're short on time.", Approach.RUSHED),
        ("Thank you, but you really must get in the shower.", Approach.FORCEFUL),
    ],
)
def test_mixed_messages_do_not_hide_pressure(text: str, expected: Approach) -> None:
    result = classify_approach(text)

    assert result.approach is expected, result.scores


def test_you_need_to_with_im_telling_you_is_never_respectful() -> None:
    result = classify_approach("You need to, I'm telling you.")

    assert result.approach is Approach.FORCEFUL
    assert result.scores[Approach.RESPECTFUL] == 0.0
    assert result.scores[Approach.FORCEFUL] > 4.0


def test_frustration_aimed_at_margaret_is_forceful_not_neutral() -> None:
    result = classify_approach("I'm so frustrated with you.")

    assert result.approach is Approach.FORCEFUL
    assert result.scores[Approach.RESPECTFUL] == 0.0
    assert "blames Margaret" in result.rationale


def test_classification_includes_all_scores_and_explanation() -> None:
    result = classify_approach("Please take your time, I understand this is hard.")

    assert set(result.scores) == set(Approach)
    assert result.signals
    assert "Respectful signals" in result.rationale
    assert result.model_dump()["approach"] == "respectful"
