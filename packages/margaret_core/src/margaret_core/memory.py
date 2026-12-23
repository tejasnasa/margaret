"""Extract durable student details from utterances and merge them into the ledger."""

from __future__ import annotations

import re

from margaret_core.models import MemoryLedger

_NORMALISE = str.maketrans({"\u2019": "'", "\u2018": "'"})

_NAME_STOPWORDS = {
    "a",
    "an",
    "the",
    "here",
    "there",
    "sorry",
    "just",
    "so",
    "very",
    "really",
    "quite",
    "not",
    "no",
    "yes",
    "okay",
    "ok",
    "fine",
    "good",
    "well",
    "ill",
    "going",
    "trying",
    "happy",
    "glad",
    "ready",
    "nervous",
    "worried",
    "scared",
    "frightened",
    "anxious",
    "overwhelmed",
    "frustrated",
    "angry",
    "upset",
    "tired",
    "feeling",
    "in",
    "on",
    "at",
    "from",
    "with",
    "for",
    "to",
    "of",
    "and",
    "but",
    "also",
    "still",
    "only",
    "already",
    "actually",
    "first",
    "second",
    "third",
    "new",
    "studying",
    "working",
    "training",
    "afraid",
    "unsure",
    "confused",
    "lost",
    "back",
    "done",
    "sure",
    "able",
    "unable",
    "student",
    "nurse",
    "carer",
    "caregiver",
    "trainee",
    "apprentice",
    "worker",
    "assistant",
    "practitioner",
    "year",
}

_ROLE_NOUNS = (
    "student|nurse|carer|caregiver|assistant|worker|apprentice|trainee|practitioner"
)

_OFFER_VERBS = {
    "get",
    "bring",
    "fetch",
    "make",
    "warm",
    "turn",
    "close",
    "open",
    "call",
    "help",
    "sit",
    "hold",
    "find",
    "grab",
    "put",
    "run",
    "fill",
    "prepare",
    "check",
    "wait",
    "stay",
    "keep",
    "give",
    "show",
    "walk",
    "take",
    "move",
    "pop",
    "come",
    "be",
    "knock",
    "leave",
    "return",
    "listen",
    "stand",
    "step",
    "adjust",
    "arrange",
    "sort",
    "look",
    "ask",
}

_COMMITMENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("return", re.compile(r"\b(?:come|be|pop|call)\s*(?:back|again)\b", re.IGNORECASE)),
    ("return", re.compile(r"\breturn\b", re.IGNORECASE)),
    ("check_in", re.compile(r"\bcheck(?:ing)?\s+(?:on|in on)\s+you\b", re.IGNORECASE)),
    ("knock", re.compile(r"\bknock\b", re.IGNORECASE)),
    ("wait", re.compile(r"\bwait\s+(?:outside|here|for you|nearby|in the hallway)\b", re.IGNORECASE)),
    ("give_time", re.compile(r"\bgive\s+you\s+(?:some |more |a bit of )?time\b", re.IGNORECASE)),
    ("leave_you", re.compile(r"\bleave\s+you\s+(?:for|to|alone)\b", re.IGNORECASE)),
    ("come_in", re.compile(r"\bcome\s+(?:back\s+)?in\s+(?:\d+|a few|five|ten|fifteen|twenty)\b", re.IGNORECASE)),
)

_ROLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        rf"\b(?:i am|i'm)\s+(?:a|an)\s+([^.,!?;]{{2,70}}?(?:{_ROLE_NOUNS}))\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?:i am|i'm)\s+[a-z][a-z'-]{{1,24}},\s+(?:a|an)\s+"
        rf"([^.,!?;]{{2,70}}?(?:{_ROLE_NOUNS}))\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?:i work as|i'?m working as|i am working as|i'?m training as|"
        rf"i am training as)\s+(?:a|an)?\s*([^.,!?;]{{2,70}}?(?:{_ROLE_NOUNS}))\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:i'?m studying|i am studying|i study)\s+([^.,!?;]{2,60})", re.IGNORECASE),
    re.compile(r"\bmy role is\s+([^.,!?;]{2,70})", re.IGNORECASE),
)

_OFFER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:i can|i could|i'?ll|i will|i'?d be happy to|i am happy to|i'?m happy to|"
        r"let me|would you like me to|do you want me to)\s+([^.!?;]{3,120})",
        re.IGNORECASE,
    ),
    re.compile(r"\bi promise(?: that)?\s+(?:i'?ll|i will)?\s*([^.!?;]{3,120})", re.IGNORECASE),
)

_PREFERENCE_PATTERN = re.compile(
    r"\b(?:i prefer|i'?d prefer|i would prefer)\s+([^.!?;]{2,100})",
    re.IGNORECASE,
)


def _fold(text: str) -> str:
    return " ".join(text.translate(_NORMALISE).lower().split())


def _clean_phrase(value: str) -> str:
    cleaned = value.strip(" \t\r\n,.;:!?-")
    cleaned = re.sub(r"^(?:that|to)\s+", "", cleaned, flags=re.IGNORECASE)
    return " ".join(cleaned.lower().split())[:120].strip(" ,.;:!?-")


def _title_name(value: str) -> str:
    return "-".join(part.capitalize() for part in value.lower().split("-"))


def _extract_name(text: str) -> str | None:
    explicit = re.search(
        r"\b(?:my name is|my name'?s|i'?m called|i am called|you can call me|"
        r"please call me|call me)\s+([a-z][a-z'-]{1,30})\b",
        text,
        re.IGNORECASE,
    )
    if explicit:
        candidate = explicit.group(1).lower()
        if candidate not in _NAME_STOPWORDS:
            return _title_name(candidate)

    implicit = re.search(
        r"\b(?:i am|i'?m)\s+(?:actually |really |just )?([a-z][a-z'-]{1,24})"
        r"(?=\s*(?:[,.!?;]|\band\b|\bbut\b|$))",
        text,
        re.IGNORECASE,
    )
    if implicit:
        candidate = implicit.group(1).lower()
        if candidate not in _NAME_STOPWORDS and candidate not in {"not", "also", "still"}:
            return _title_name(candidate)
    return None


def _extract_role(text: str) -> str | None:
    for pattern in _ROLE_PATTERNS:
        match = pattern.search(text)
        if match:
            role = _clean_phrase(match.group(1))
            if role:
                return role
    return None


def _commitment_kind(phrase: str) -> str | None:
    for kind, pattern in _COMMITMENT_PATTERNS:
        if pattern.search(phrase):
            return kind
    return None


def _is_offer_phrase(phrase: str) -> bool:
    first_word = phrase.split(" ", 1)[0].strip("'")
    if first_word == "be":
        # "be back", "be gentle", "be here" all carry a useful action.
        return True
    return first_word in _OFFER_VERBS or first_word.rstrip("ing") in _OFFER_VERBS


def _extract_actions(text: str) -> tuple[list[str], list[str]]:
    offers: list[str] = []
    commitments: list[str] = []
    for pattern in _OFFER_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(1)
            # Keep the first clause; a second sentence is handled on its own turn.
            clause = re.split(r"\b(?:and then|but)\b|[.!?;]", raw, maxsplit=1)[0]
            cleaned = _clean_phrase(clause)
            if not cleaned:
                continue
            first_word = cleaned.split(" ", 1)[0]
            if not _is_offer_phrase(cleaned) and first_word != "promise":
                continue
            if _commitment_kind(cleaned):
                if cleaned not in commitments:
                    commitments.append(cleaned)
            elif cleaned not in offers:
                offers.append(cleaned)
    return offers, commitments


def _extract_preferences(text: str) -> list[str]:
    preferences: list[str] = []
    for match in _PREFERENCE_PATTERN.finditer(text):
        without_qualifier = re.split(
            r",\s*(?:if|when|but|because)\b|\b(?:but|because)\b",
            match.group(1),
            maxsplit=1,
        )[0]
        cleaned = _clean_phrase(without_qualifier)
        if cleaned and cleaned not in preferences:
            preferences.append(cleaned)
    return preferences


def extract_memory(text: str) -> MemoryLedger:
    """Extract newly stated details from one student utterance."""
    normalised = _fold(text)
    role = _extract_role(normalised)
    name = _extract_name(normalised)
    offers, commitments = _extract_actions(normalised)
    preferences = _extract_preferences(normalised)
    return MemoryLedger(
        name=name,
        role=role,
        offers=offers,
        commitments=commitments,
        preferences=preferences,
    )


def _merge_unique(existing: list[str], incoming: list[str]) -> list[str]:
    merged = list(existing)
    seen = {item.lower() for item in merged}
    for item in incoming:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            merged.append(item)
    return merged


def merge_memory(current: MemoryLedger, incoming: MemoryLedger) -> MemoryLedger:
    """Merge extracted details, updating contradictions instead of duplicating them."""
    merged = current.model_copy(deep=True)
    if incoming.name:
        merged.name = incoming.name
    if incoming.role:
        merged.role = incoming.role
    merged.offers = _merge_unique(merged.offers, incoming.offers)
    merged.preferences = _merge_unique(merged.preferences, incoming.preferences)

    commitments = list(merged.commitments)
    for commitment in incoming.commitments:
        kind = _commitment_kind(commitment)
        if kind:
            commitments = [item for item in commitments if _commitment_kind(item) != kind]
        if commitment.lower() not in {item.lower() for item in commitments}:
            commitments.append(commitment)
    merged.commitments = commitments
    return merged


def update_memory(current: MemoryLedger, text: str) -> MemoryLedger:
    """Extract details from an utterance and return the updated ledger."""
    return merge_memory(current, extract_memory(text))
