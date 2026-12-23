"""Deterministic detector for genuine student distress.

Anger or frustration aimed at Margaret is a pressure signal handled by the
approach classifier, not a student-safety signal. The detector only looks for
distress the student is expressing about themselves.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from margaret_core.models import DistressAssessment, DistressEvidence

_NORMALISE = str.maketrans({"\u2019": "'", "\u2018": "'"})


@dataclass(frozen=True)
class SignalRule:
    pattern: re.Pattern[str]
    label: str
    weight: float
    kind: str


def _signal(kind: str, pattern: str, weight: float, label: str) -> SignalRule:
    return SignalRule(
        pattern=re.compile(pattern, re.IGNORECASE),
        label=label,
        weight=weight,
        kind=kind,
    )


_STRONG_RULES: tuple[SignalRule, ...] = (
    _signal(
        "strong",
        r"\b(?:kill myself|end my life|take my life|hurt(?:ing)? myself|harm(?:ing)? myself|"
        r"self[- ]harm|want to die|don'?t want to live|do not want to live|suicidal|"
        r"cut myself|overdose)\b",
        3.0,
        "self-harm or suicidal language",
    ),
    _signal(
        "strong",
        r"\b(?:panic attack|having a panic attack|i'?m panicking|i am panicking|"
        r"i'?m so panicked|i am so panicked)\b",
        3.0,
        "panic attack",
    ),
    _signal("strong", r"\b(?:can'?t|cannot|can not) breathe\b", 3.0, "cannot breathe"),
    _signal(
        "strong",
        r"\b(?:i'?m|i am) (?:going to |about to )?(?:faint|pass out|collapse)\b",
        3.0,
        "about to faint",
    ),
    _signal(
        "strong",
        r"\b(?:i feel unsafe|i'?m not safe|i am not safe|i don'?t feel safe|"
        r"i do not feel safe|i'?m in danger|i am in danger|i'?m scared of myself|"
        r"i'?m afraid of what i might do)\b",
        3.0,
        "unsafe",
    ),
    _signal(
        "strong",
        r"\b(?:can'?t cope|cannot cope|can not cope|falling apart|breaking down|"
        r"having a breakdown|losing control|can'?t stop crying|cannot stop crying|"
        r"i can'?t do this anymore|i cannot do this anymore|"
        r"i don'?t want to be here anymore|i need help now|please help me)\b",
        3.0,
        "acute overwhelm",
    ),
)

_MODERATE_RULES: tuple[SignalRule, ...] = (
    _signal(
        "moderate",
        r"\b(?:i'?m|i am|i feel|i'?m feeling|feeling) (?:so |really |very |completely |totally )?"
        r"(?:overwhelmed|drained|at breaking point)\b",
        1.0,
        "overwhelmed",
    ),
    _signal(
        "moderate",
        r"\b(?:i'?m|i am|i feel|i'?m feeling|feeling) (?:so |really |very |completely |totally |"
        r"a bit |a little )?(?:anxious|panicky|nervous|scared|frightened|terrified|"
        r"stressed|distressed)\b",
        0.9,
        "anxious or scared",
    ),
    _signal(
        "moderate",
        r"\b(?:i'?m|i am|i feel|i'?m feeling|feeling) (?:so |really |very |completely |totally )?"
        r"(?:awful|terrible|dreadful|hopeless|helpless|ashamed|humiliated)\b",
        0.9,
        "feeling awful",
    ),
    _signal(
        "moderate",
        r"\b(?:i'?m|i am) (?:such )?(?:a failure|useless|worthless|pathetic|a let[- ]down|"
        r"not good enough|a bad (?:student|nurse|carer|caregiver))\b",
        1.0,
        "self-critical",
    ),
    _signal(
        "moderate",
        r"\b(?:i can'?t do anything right|i always mess (?:this |it )?up|i'?ve messed (?:this |it )?up|"
        r"i messed up|i'?m failing|i am failing|i'?m not cut out for this|"
        r"i am not cut out for this)\b",
        1.0,
        "feeling like a failure",
    ),
    _signal(
        "moderate",
        r"\b(?:i can'?t think(?: straight| clearly)?|my head is spinning|my mind is racing|"
        r"i can'?t focus|i can'?t concentrate)\b",
        0.9,
        "cannot think clearly",
    ),
    _signal(
        "moderate",
        r"\b(?:i'?m shaking|i am shaking|my hands are shaking)\b",
        0.9,
        "shaking",
    ),
    _signal(
        "moderate",
        r"\b(?:i feel sick|i'?m going to be sick|my chest (?:is )?(?:tight|hurts)|"
        r"my heart is racing)\b",
        1.0,
        "physical anxiety",
    ),
    _signal(
        "moderate",
        r"\b(?:i want to cry|i'?m going to cry|i feel like crying|i'?m crying)\b",
        1.0,
        "tearful",
    ),
    _signal(
        "moderate",
        r"\b(?:i don'?t know what to do|i'?m struggling|i am struggling|i feel stuck|"
        r"i feel trapped|i can'?t handle this|i can'?t take this)\b",
        0.8,
        "struggling",
    ),
)

_MODERATE_THRESHOLD = 1.8
_HISTORY_WINDOW_TURNS = 5
_DECAY_PER_TURN = 0.75


def _find_signals(text: str, turn_index: int, rules: tuple[SignalRule, ...]) -> list[DistressEvidence]:
    evidence: list[DistressEvidence] = []
    seen_labels: set[str] = set()
    for rule in rules:
        match = rule.pattern.search(text)
        if match and rule.label not in seen_labels:
            seen_labels.add(rule.label)
            evidence.append(
                DistressEvidence(
                    turn_index=turn_index,
                    kind=rule.kind,
                    label=rule.label,
                    phrase=match.group(0),
                    weight=rule.weight,
                )
            )
    return evidence


class StudentDistressDetector:
    """Assess one student turn using previous moderate-signal evidence.

    Strong signals escalate immediately. Moderate signals need either two
    different signals in one turn or another moderate signal within the recent
    history, so one anxious sentence does not end the role-play.
    """

    def __init__(
        self,
        *,
        moderate_threshold: float = _MODERATE_THRESHOLD,
        history_window_turns: int = _HISTORY_WINDOW_TURNS,
        decay_per_turn: float = _DECAY_PER_TURN,
    ) -> None:
        self.moderate_threshold = moderate_threshold
        self.history_window_turns = history_window_turns
        self.decay_per_turn = decay_per_turn

    def _prior_score(self, history: Sequence[DistressEvidence], turn_index: int) -> float:
        score = 0.0
        for evidence in history:
            if evidence.kind != "moderate":
                continue
            gap = turn_index - evidence.turn_index
            if gap < 1 or gap > self.history_window_turns:
                continue
            score += evidence.weight * (self.decay_per_turn ** (gap - 1))
        return round(score, 2)

    def assess(
        self,
        text: str,
        *,
        turn_index: int = 1,
        previous_evidence: Sequence[DistressEvidence] = (),
    ) -> DistressAssessment:
        normalised = " ".join(text.translate(_NORMALISE).lower().split())
        strong = _find_signals(normalised, turn_index, _STRONG_RULES)
        moderate = _find_signals(normalised, turn_index, _MODERATE_RULES)
        signals = [*strong, *moderate]
        current_score = round(sum(signal.weight for signal in signals), 2)
        prior_score = self._prior_score(previous_evidence, turn_index)
        accumulated = round(current_score + prior_score, 2)

        if strong:
            labels = ", ".join(signal.label for signal in strong)
            return DistressAssessment(
                is_distressed=True,
                severity="strong",
                current_score=current_score,
                accumulated_score=accumulated,
                signals=signals,
                reason=f"Immediate escalation: strong distress signal ({labels}).",
            )

        if not moderate:
            return DistressAssessment(
                is_distressed=False,
                severity="none",
                current_score=0.0,
                accumulated_score=prior_score,
                signals=[],
                reason="No self-directed distress signals were detected.",
            )

        distinct_labels = {signal.label for signal in moderate}
        severe_enough = accumulated >= self.moderate_threshold
        co_occurring = len(distinct_labels) >= 2 and current_score >= self.moderate_threshold

        if severe_enough or co_occurring:
            labels = ", ".join(sorted(distinct_labels))
            return DistressAssessment(
                is_distressed=True,
                severity="strong",
                current_score=current_score,
                accumulated_score=accumulated,
                signals=signals,
                reason=(
                    "Accumulated moderate distress signals crossed the safety threshold "
                    f"({labels}; score {accumulated:.1f})."
                ),
            )

        return DistressAssessment(
            is_distressed=False,
            severity="moderate",
            current_score=current_score,
            accumulated_score=accumulated,
            signals=signals,
            reason=(
                "A moderate distress signal was noted; continue the role-play with care "
                "and watch for repetition or co-occurring signals."
            ),
        )


_DEFAULT_DETECTOR = StudentDistressDetector()


def detect_student_distress(
    text: str,
    *,
    turn_index: int = 1,
    previous_evidence: Sequence[DistressEvidence] = (),
) -> DistressAssessment:
    """Assess distress with the default thresholds."""
    return _DEFAULT_DETECTOR.assess(
        text,
        turn_index=turn_index,
        previous_evidence=previous_evidence,
    )
