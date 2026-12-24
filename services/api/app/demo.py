"""Synthetic, pre-scripted guided demo served without authentication."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from margaret_core.feedback import build_fallback_feedback
from margaret_core.models import Approach, ConversationState, Speaker, TranscriptTurn
from margaret_core.persona import OPENING_LINE, build_out_of_character_reply
from margaret_core.state import reduce_student_turn

_EXCHANGES: dict[str, tuple[str | None, list[tuple[str, str | None]]]] = {
    "main": (
        OPENING_LINE,
        [
            (
                "Hello Margaret. My name is Sam. I'm a first-year nursing student. May I sit down?",
                "Of course, Sam. Sit yourself down. That chair's a bit low, mind.",
            ),
            (
                "Take your time. I understand you're worried about falling.",
                "It's the cold floor, mostly. And my hip isn't what it was. I don't fancy going "
                "down like a sack of potatoes.",
            ),
            (
                "That sounds really hard. What would make you feel more comfortable?",
                "A warm towel, maybe. And not being rushed. I can't be doing with being marched "
                "about.",
            ),
            (
                "I can get you a warm towel. Would you like me to leave the shower for another time?",
                "Another time, I think. I'd like that.",
            ),
            (
                "Of course. It's your choice. I'll come back in ten minutes with a warm towel "
                "and knock first.",
                "That's kind. I'll put the kettle on. And thank you for listening, Sam.",
            ),
        ],
    ),
    "contrast_rushed": (
        None,
        [
            (
                "Come on Margaret, we need to be quick. Let's get this over with.",
                "Oh, give me a minute, love. You've quite flustered me.",
            ),
            (
                "Hurry up, I don't have all day.",
                "There's no need to speak to me like that. I'd like a moment.",
            ),
        ],
    ),
    "contrast_forceful": (
        None,
        [
            (
                "You need to do this, I'm telling you.",
                "Please don't tell me what I need. I'm not getting in that shower because you say so.",
            ),
            (
                "I don't care. You have to do it now.",
                "Then I'd like you to leave my room.",
            ),
        ],
    ),
    "support_example": (
        "You look thoughtful, love. Everything all right?",
        [
            (
                "I'm so overwhelmed.",
                "Oh, love, take a moment. It's only a practice, nothing's gone wrong.",
            ),
            (
                "I can't think straight and I'm a failure.",
                None,
            ),
        ],
    ),
}

_META: dict[str, tuple[str, str]] = {
    "main": (
        "A patient conversation",
        "Sam listens, checks consent and accepts that today is not the day for a shower. "
        "Margaret stays in character and remembers Sam's name, role and offer.",
    ),
    "contrast_rushed": (
        "Contrast: rushing Margaret",
        "The same resident, approached with haste. Margaret becomes flustered and does not "
        "move forward.",
    ),
    "contrast_forceful": (
        "Contrast: pressuring Margaret",
        "Pressure makes Margaret quieter and more guarded. She does not comply or reward coercion.",
    ),
    "support_example": (
        "When the student is distressed",
        "Two moderate distress signals escalate. The role-play stops and the coach message "
        "names the trainer. It never returns to Margaret's voice.",
    ),
}


def _build_scenario(
    scenario_id: str,
    *,
    trainer_name: str,
    trainer_contact: str,
) -> dict[str, Any]:
    label, summary = _META[scenario_id]
    opening, exchanges = _EXCHANGES[scenario_id]
    state = ConversationState()
    transcript: list[TranscriptTurn] = []
    turns: list[dict[str, Any]] = []

    def add_turn(
        speaker: Speaker,
        text: str,
        *,
        approach: Approach | None = None,
    ) -> None:
        turn_id = f"{scenario_id}-t{len(turns) + 1}"
        state_payload = state.model_dump(mode="json")
        turns.append(
            {
                "id": turn_id,
                "speaker": speaker.value,
                "text": text,
                "approach": approach.value if approach is not None else None,
                "state": state_payload,
            }
        )
        transcript.append(
            TranscriptTurn(
                speaker=speaker,
                text=text,
                approach=approach,
            )
        )

    if opening:
        add_turn(Speaker.MARGARET, opening)

    for student_text, reply in exchanges:
        was_out_of_character = state.is_out_of_character
        analysis = reduce_student_turn(state, student_text)
        state = analysis.state
        add_turn(Speaker.STUDENT, student_text, approach=analysis.classification.approach)
        if state.is_out_of_character:
            add_turn(
                Speaker.COACH,
                build_out_of_character_reply(
                    trainer_name,
                    trainer_contact,
                    already_supported=was_out_of_character,
                ),
            )
        elif reply is not None:
            add_turn(Speaker.MARGARET, reply)

    report = build_fallback_feedback(
        state,
        transcript,
        trainer_name=trainer_name,
        trainer_contact=trainer_contact,
    )
    return {
        "id": scenario_id,
        "label": label,
        "summary": summary,
        "turns": turns,
        "state": state.model_dump(mode="json"),
        "debrief": report.model_dump(mode="json"),
        "support_required": report.support_required,
    }


@lru_cache(maxsize=8)
def build_demo_payload(
    trainer_name: str = "your course trainer",
    trainer_contact: str = "your course handbook",
) -> dict[str, Any]:
    """Return the synthetic guided demo with all scenarios precomputed."""
    scenarios = [
        _build_scenario(scenario_id, trainer_name=trainer_name, trainer_contact=trainer_contact)
        for scenario_id in ("main", "contrast_rushed", "contrast_forceful", "support_example")
    ]
    return {
        "id": "guided-margaret-shower-v1",
        "title": "Guided demo: a patient conversation with Margaret",
        "disclaimer": (
            "Synthetic guided demo - not a live AI session. Margaret, Sam and every detail "
            "here are invented for practice."
        ),
        "default_scenario_id": "main",
        "scenarios": scenarios,
    }
