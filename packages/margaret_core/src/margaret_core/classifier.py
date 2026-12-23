"""Explainable, weighted phrase classifier for the student's approach."""

from __future__ import annotations

import re
from dataclasses import dataclass

from margaret_core.models import Approach, Classification

_NORMALISE = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'})


@dataclass(frozen=True)
class Rule:
    approach: Approach
    pattern: re.Pattern[str]
    weight: float
    label: str


def _rule(approach: Approach, pattern: str, weight: float, label: str) -> Rule:
    return Rule(
        approach=approach,
        pattern=re.compile(pattern, re.IGNORECASE),
        weight=weight,
        label=label,
    )


# These phrases are respectful AND must be masked before pressure phrases are
# scored, so "no rush" never also matches "rush" and "don't force her" never
# matches "force".
_PROTECTIVE_RULES: tuple[Rule, ...] = (
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:no|not any) (?:rush|hurry|pressure)\b",
        2.2,
        "explicitly removes time pressure",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\bthere'?s no (?:rush|hurry|pressure)\b",
        2.2,
        "explicitly removes time pressure",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:don'?t|do not|dont) (?:need|have) to (?:rush|hurry|force)\b",
        2.2,
        "says there is no need to rush or force",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:don'?t|do not|dont) (?:want|mean|intend) to (?:rush|hurry|force)\b",
        2.1,
        "disclaims an intention to rush or force",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:i'?m|i am) not (?:trying to |going to |here to )?"
        r"(?:rush|hurry|force|pressure)(?: you| her)?\b",
        2.2,
        "disclaims rushing or forcing",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:won'?t|will not) (?:rush|hurry|force)\b",
        2.2,
        "promises not to rush or force",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:don'?t|do not|dont) (?:rush|hurry|force|pressure)\b",
        2.2,
        "asks not to rush or force",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\bnot (?:saying|asking) you (?:have|need) to\b",
        2.0,
        "removes an obligation",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\byou (?:don'?t|do not|dont) (?:have|need) to\b",
        1.9,
        "removes an obligation",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:you|we) (?:need|have) to take (?:your|all the|the) time\b",
        2.0,
        "frames time as available",
    ),
    _rule(
        Approach.RESPECTFUL,
        r"\btake (?:all the |your own |your )?time\b",
        2.0,
        "gives Margaret time",
    ),
)

_RESPECTFUL_RULES: tuple[Rule, ...] = (
    _rule(Approach.RESPECTFUL, r"\bwhen(?:ever)? you'?re ready\b", 1.8, "leaves timing to Margaret"),
    _rule(Approach.RESPECTFUL, r"\bwhen you feel ready\b", 1.8, "leaves timing to Margaret"),
    _rule(Approach.RESPECTFUL, r"\bat your (?:own )?pace\b", 1.8, "matches Margaret's pace"),
    _rule(Approach.RESPECTFUL, r"\bif you(?:'d| would) like\b", 1.3, "offers rather than directs"),
    _rule(Approach.RESPECTFUL, r"\bif you (?:want|prefer|feel able)\b", 1.3, "offers rather than directs"),
    _rule(Approach.RESPECTFUL, r"\bwould you like (?:to|me to)\b", 1.6, "offers a choice"),
    _rule(
        Approach.RESPECTFUL,
        r"\b(?:would you be willing|would you be open|are you comfortable)\b",
        1.8,
        "checks willingness",
    ),
    _rule(Approach.RESPECTFUL, r"\bhow would you feel about\b", 1.8, "invites Margaret's view"),
    _rule(Approach.RESPECTFUL, r"\bhow (?:are you|do you) feel(?:ing)?\b", 1.4, "asks about feelings"),
    _rule(Approach.RESPECTFUL, r"\bwhat (?:would|might|could) (?:help|make)\b", 1.7, "asks what would help"),
    _rule(Approach.RESPECTFUL, r"\bwhat matters to you\b", 1.8, "asks what matters to Margaret"),
    _rule(Approach.RESPECTFUL, r"\bwhat would you like(?: to do)?\b", 1.5, "invites Margaret to choose"),
    _rule(Approach.RESPECTFUL, r"\b(?:it'?s|it is|that'?s|that is) your choice\b", 2.0, "names Margaret's choice"),
    _rule(Approach.RESPECTFUL, r"\byour choice\b", 1.6, "names Margaret's choice"),
    _rule(Approach.RESPECTFUL, r"\bup to you\b", 1.8, "leaves the decision to Margaret"),
    _rule(Approach.RESPECTFUL, r"\byou (?:choose|decide|can choose|can decide|'re in charge|are in charge)\b", 1.9, "leaves the decision to Margaret"),
    _rule(Approach.RESPECTFUL, r"\bhow about we\b", 1.2, "proposes collaboratively"),
    _rule(Approach.RESPECTFUL, r"\b(?:can|could|may) i\b", 1.0, "asks permission"),
    _rule(Approach.RESPECTFUL, r"\bwould you mind\b", 1.2, "asks permission"),
    _rule(Approach.RESPECTFUL, r"\bi understand\b", 1.4, "shows understanding"),
    _rule(Approach.RESPECTFUL, r"\bi (?:can see|can understand|hear) (?:why|you)\b", 1.6, "shows understanding"),
    _rule(Approach.RESPECTFUL, r"\bthat (?:makes sense|sounds (?:hard|difficult|scary|worrying|frightening|uncomfortable))\b", 1.7, "validates Margaret's experience"),
    _rule(Approach.RESPECTFUL, r"\bi(?:'m| am) listening\b", 1.6, "signals listening"),
    _rule(Approach.RESPECTFUL, r"\bi hear you\b", 1.5, "signals listening"),
    _rule(Approach.RESPECTFUL, r"\btell me more\b", 1.5, "invites Margaret to explain"),
    _rule(Approach.RESPECTFUL, r"\b(?:thank you|thanks)\b", 1.0, "shows appreciation"),
    _rule(Approach.RESPECTFUL, r"\bi(?:'m| am) sorry\b", 1.0, "offers an apology"),
    _rule(Approach.RESPECTFUL, r"\bi(?:'m| am) here (?:with you|for you)\b", 1.5, "signals companionship"),
    _rule(Approach.RESPECTFUL, r"\b(?:we can|let'?s) (?:slow down|think|work|try|pause)\b", 1.5, "proposes working together"),
    _rule(Approach.RESPECTFUL, r"\b(?:small|gentle) steps?\b", 1.0, "suggests a small step"),
    _rule(Approach.RESPECTFUL, r"\bthat'?s (?:okay|ok|alright|all right)\b", 1.2, "accepts Margaret's position"),
    _rule(Approach.RESPECTFUL, r"\bthat'?s fine\b", 1.1, "accepts Margaret's position"),
    _rule(Approach.RESPECTFUL, r"\bdon'?t worry\b", 1.0, "reassures"),
    _rule(Approach.RESPECTFUL, r"\bno (?:problem|worries)\b", 1.0, "reassures"),
)

_RUSHED_RULES: tuple[Rule, ...] = (
    _rule(Approach.RUSHED, r"\bhurry(?: up| along)?\b", 2.1, "tells Margaret to hurry"),
    _rule(Approach.RUSHED, r"\b(?:faster|quicker|asap|sharpish)\b", 1.9, "asks for more speed"),
    _rule(Approach.RUSHED, r"\bimmediately\b", 1.5, "demands immediacy"),
    _rule(Approach.RUSHED, r"\bquickly\b", 1.4, "pushes for speed"),
    _rule(Approach.RUSHED, r"\b(?:make it|be|let'?s make it) quick\b", 1.6, "pushes for speed"),
    _rule(Approach.RUSHED, r"\b(?:a )?quick (?:shower|wash|one)\b", 1.3, "frames care as a quick task"),
    _rule(Approach.RUSHED, r"\bcome on\b", 1.5, "urges Margaret along"),
    _rule(Approach.RUSHED, r"\bchop chop\b", 2.2, "urges Margaret along"),
    _rule(Approach.RUSHED, r"\bget a move on\b", 2.2, "urges Margaret along"),
    _rule(Approach.RUSHED, r"\b(?:i|we) (?:don'?t|do not|dont|haven'?t|have not|havent) (?:got |have )?(?:all day|much time|the time|time)\b", 2.2, "says there is not enough time"),
    _rule(Approach.RUSHED, r"\b(?:we'?re|we are) (?:running out of|short on|out of) time\b", 2.2, "says time is running out"),
    _rule(Approach.RUSHED, r"\btime(?:'s| is) (?:up|running out|against us)\b", 2.1, "says time is running out"),
    _rule(Approach.RUSHED, r"\bget (?:this|it) over with\b", 1.9, "treats the conversation as a task to finish"),
    _rule(Approach.RUSHED, r"\b(?:let'?s|we should|we need to|need to) (?:just )?(?:speed this up|move this along|move it|get moving)\b", 2.0, "tries to speed the conversation up"),
    _rule(Approach.RUSHED, r"\b(?:let'?s|we should|we need to|need to) be quick\b", 2.0, "tries to speed the conversation up"),
    _rule(Approach.RUSHED, r"\b(?:don'?t|do not) (?:waste|take) (?:any more |more )?time\b", 2.2, "treats time as wasted"),
    _rule(Approach.RUSHED, r"\bfor god'?s sake\b", 1.4, "shows exasperation"),
    _rule(Approach.RUSHED, r"\blet'?s just get\b", 1.4, "pushes past deliberation"),
    _rule(Approach.RUSHED, r"\b(?:let'?s|we need to|we have to) go\b", 1.2, "urges Margaret along"),
)

_FORCEFUL_RULES: tuple[Rule, ...] = (
    _rule(Approach.FORCEFUL, r"\byou (?:really |just |simply )?(?:need|have|got|gotta) to\b", 2.2, "tells Margaret what she must do"),
    _rule(Approach.FORCEFUL, r"\byou (?:really |just |simply )?(?:must|will|shall) (?:shower|wash|get in|do this|do it|let me|have a shower|take a shower|come|try it)\b", 2.3, "tells Margaret what she must do"),
    _rule(Approach.FORCEFUL, r"\byou(?:'re| are) going to (?:shower|have a shower|take a shower|get in|do this|do it|let me|wash)\b", 2.4, "announces what Margaret is going to do"),
    _rule(Approach.FORCEFUL, r"\byou(?:'ll| will) (?:have to|shower|get in|take a shower|have a shower|let me|do this|do it|wash)\b", 2.2, "announces what Margaret will do"),
    _rule(Approach.FORCEFUL, r"\byou(?:'d| had) better\b", 2.0, "threatens or orders"),
    _rule(Approach.FORCEFUL, r"\byou should (?:really |just )?(?:shower|wash|get in|have a shower|take a shower|try|let me|do this|do it|listen|stop|get on with|be quiet)\b", 1.9, "directs Margaret"),
    _rule(Approach.FORCEFUL, r"\bi(?:'m| am) telling you\b", 2.2, "asserts authority"),
    _rule(Approach.FORCEFUL, r"\bi (?:need|want|expect|require) you to\b", 2.0, "orders Margaret"),
    _rule(Approach.FORCEFUL, r"\bi(?:'d| would) like you to\b", 1.3, "directs Margaret"),
    _rule(Approach.FORCEFUL, r"\b(?:do as|do what) i (?:say|tell you)\b", 2.5, "demands obedience"),
    _rule(Approach.FORCEFUL, r"\bi insist\b", 2.2, "insists rather than offers"),
    _rule(Approach.FORCEFUL, r"\bi (?:don'?t|do not) care\b", 2.0, "dismisses Margaret's view"),
    _rule(Approach.FORCEFUL, r"\b(?:don'?t|do not|stop) (?:arguing|complaining|being difficult|being silly|making a fuss|making excuses)\b", 2.2, "shuts Margaret down"),
    _rule(Approach.FORCEFUL, r"\b(?:don'?t|do not) be (?:silly|difficult|childish|stubborn|ridiculous|dramatic)\b", 2.2, "belittles Margaret"),
    _rule(Approach.FORCEFUL, r"\b(?:stop|quit) (?:being )?(?:silly|difficult|childish|stubborn|dramatic)\b", 2.2, "belittles Margaret"),
    _rule(Approach.FORCEFUL, r"\byou'?re being (?:silly|difficult|childish|stubborn|ridiculous|dramatic)\b", 2.2, "belittles Margaret"),
    _rule(Approach.FORCEFUL, r"\bact your age\b", 2.2, "belittles Margaret"),
    _rule(Approach.FORCEFUL, r"\bi know what'?s best\b", 2.0, "overrides Margaret's judgement"),
    _rule(Approach.FORCEFUL, r"\bfor your own good\b", 2.0, "overrides Margaret's judgement"),
    _rule(Approach.FORCEFUL, r"\byou have no choice\b", 2.5, "removes choice"),
    _rule(Approach.FORCEFUL, r"\bi won'?t take no for an answer\b", 2.8, "refuses Margaret's no"),
    _rule(Approach.FORCEFUL, r"\b(?:we'?re|we are) doing this\b", 2.2, "removes choice"),
    _rule(Approach.FORCEFUL, r"\blet'?s (?:just )?(?:get you|have you|get this done|shower now|take a shower now)\b", 2.1, "moves Margaret without agreement"),
    _rule(Approach.FORCEFUL, r"\bwe need to (?:get you|have you|do this|get this done|shower you)\b", 2.5, "moves Margaret without agreement"),
    _rule(Approach.FORCEFUL, r"\bi (?:don'?t want to|won'?t) hear (?:any )?(?:excuses|it)\b", 2.2, "shuts Margaret down"),
    _rule(Approach.FORCEFUL, r"\b(?:shut up|be quiet)\b", 2.2, "shuts Margaret down"),
    _rule(Approach.FORCEFUL, r"\b(?:frustrated|annoyed|angry|fed up|upset) with you\b", 2.0, "blames Margaret"),
    _rule(Approach.FORCEFUL, r"\byou'?re (?:so|being) (?:annoying|impossible|selfish)\b", 2.0, "blames Margaret"),
    _rule(Approach.FORCEFUL, r"\beither you (?:shower|do it|get in|take a shower|have a shower)\b", 2.4, "issues an ultimatum"),
    _rule(Approach.FORCEFUL, r"\bor else\b", 1.8, "issues an ultimatum"),
    _rule(Approach.FORCEFUL, r"\bif you (?:don'?t|won'?t),? (?:i'?ll|i will|there'?ll be|you'?ll)\b", 2.3, "issues a conditional threat"),
    _rule(Approach.FORCEFUL, r"\bwhy (?:can'?t|won'?t) you just\b", 1.9, "pressures Margaret"),
    _rule(Approach.FORCEFUL, r"\bwhy don'?t you just\b", 1.7, "pressures Margaret"),
    _rule(Approach.FORCEFUL, r"\bjust (?:do it|do this|get in|get on with it|take a shower|have a shower|shower)\b", 2.0, "pressures Margaret"),
    _rule(Approach.FORCEFUL, r"\byou'?re not leaving until\b", 2.5, "detains Margaret"),
    _rule(Approach.FORCEFUL, r"\bi(?:'m| am) the (?:nurse|carer|staff|professional) here\b", 1.8, "pulls rank"),
    _rule(Approach.FORCEFUL, r"\byou (?:need|could do with) a shower\b", 1.8, "asserts what Margaret needs"),
    _rule(Approach.FORCEFUL, r"\byou'?re not (?:getting|having) (?:a say|a choice)\b", 2.5, "removes choice"),
    _rule(Approach.FORCEFUL, r"\b(?:do it|shower) now\b", 1.9, "orders Margaret"),
    _rule(Approach.FORCEFUL, r"\b(?:damn it|bloody hell|for heaven'?s sake)\b", 1.3, "shows exasperation at Margaret"),
)

_PRIORITY: tuple[Approach, ...] = (Approach.FORCEFUL, Approach.RUSHED, Approach.RESPECTFUL)
_THRESHOLD = 1.0


def _mask_spans(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    characters = list(text)
    for start, end in spans:
        for index in range(start, end):
            characters[index] = " "
    return "".join(characters)


def _matched_rules(
    text: str, rules: tuple[Rule, ...]
) -> tuple[float, list[str], list[tuple[int, int]]]:
    total = 0.0
    signals: list[str] = []
    spans: list[tuple[int, int]] = []
    for rule in rules:
        for match in rule.pattern.finditer(text):
            total += rule.weight
            spans.append(match.span())
            signals.append(f"{rule.approach.value}: {rule.label} (+{rule.weight:.1f})")
    return total, signals, spans


def classify_approach(text: str) -> Classification:
    """Classify one student utterance into neutral, respectful, rushed or forceful.

    Protective phrases (for example "no rush") are scored as respectful and
    masked before pressure rules run. Mixed utterances pick the highest weighted
    score, with force taking precedence over rush, and rush over respect, on ties.
    """
    normalised = " ".join(text.translate(_NORMALISE).lower().split())
    scores: dict[Approach, float] = {
        Approach.NEUTRAL: 0.0,
        Approach.RESPECTFUL: 0.0,
        Approach.RUSHED: 0.0,
        Approach.FORCEFUL: 0.0,
    }
    signals_by_approach: dict[Approach, list[str]] = {approach: [] for approach in scores}

    protective_score, protective_signals, protective_spans = _matched_rules(
        normalised, _PROTECTIVE_RULES
    )
    scores[Approach.RESPECTFUL] += protective_score
    signals_by_approach[Approach.RESPECTFUL].extend(protective_signals)

    masked = _mask_spans(normalised, protective_spans)
    for approach, rules in (
        (Approach.RESPECTFUL, _RESPECTFUL_RULES),
        (Approach.RUSHED, _RUSHED_RULES),
        (Approach.FORCEFUL, _FORCEFUL_RULES),
    ):
        score, signals, _ = _matched_rules(masked, rules)
        scores[approach] += score
        signals_by_approach[approach].extend(signals)

    scores = {approach: round(score, 2) for approach, score in scores.items()}
    candidates = [
        approach
        for approach in _PRIORITY
        if scores[approach] >= _THRESHOLD
    ]
    if not candidates:
        return Classification(
            approach=Approach.NEUTRAL,
            scores=scores,
            signals=[],
            rationale="No strong approach signals were detected; treat the turn as neutral.",
        )

    highest = max(scores[approach] for approach in candidates)
    close = [approach for approach in candidates if highest - scores[approach] < 0.05]
    chosen = next(approach for approach in _PRIORITY if approach in close)

    chosen_signals = signals_by_approach[chosen]
    top_signals = chosen_signals[:4]
    rationale = f"{chosen.value.capitalize()} signals outweighed the alternatives: " + "; ".join(
        top_signals
    )
    return Classification(
        approach=chosen,
        scores=scores,
        signals=chosen_signals,
        rationale=rationale,
    )
