"""Rubric fallback for end-of-session feedback, plus the LLM debrief prompt."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from margaret_core.models import (
    Approach,
    ConsentStage,
    ConversationState,
    DimensionFeedback,
    FeedbackReport,
    Moment,
    Speaker,
    TranscriptTurn,
)
from margaret_core.persona import DEFAULT_TRAINER_CONTACT, DEFAULT_TRAINER_NAME

_ACCEPTING_NO = re.compile(
    r"\b(?:that'?s (?:okay|ok|fine|alright|all right)|no (?:problem|worries)|"
    r"we don'?t have to|we do not have to|you don'?t have to|you do not have to|"
    r"we can (?:leave it|try (?:again )?later|try another time)|another time|"
    r"when(?:ever)? you'?re ready|when you feel ready|up to you|your choice|"
    r"take (?:your|all the) time)\b",
    re.IGNORECASE,
)


def _clamp(score: int, *, minimum: int = 1) -> int:
    return max(minimum, min(5, score))


def _support_required(state: ConversationState) -> bool:
    return state.support_required or state.is_out_of_character or bool(state.distress_evidence)


def _student_turns(transcript: Sequence[TranscriptTurn]) -> list[TranscriptTurn]:
    return [turn for turn in transcript if turn.speaker is Speaker.STUDENT]


def _accepted_no(turns: Sequence[TranscriptTurn]) -> bool:
    return any(_ACCEPTING_NO.search(turn.text) for turn in turns)


def _communication(state: ConversationState, support: bool) -> DimensionFeedback:
    counts = state.counts
    respectful, rushed, forceful = counts.respectful, counts.rushed, counts.forceful
    score = 3
    if respectful >= 2 and respectful > rushed + forceful:
        score += 1
    if respectful >= 3 and rushed == 0 and forceful == 0:
        score += 1
    if rushed > respectful:
        score -= 1
    if rushed > 0 and respectful == 0:
        score -= 1
    if forceful > 0 and respectful == 0:
        score -= 1
    if forceful >= 2 or (forceful >= 1 and (rushed >= 1 or respectful == 0)):
        score -= 1
    if forceful > 0:
        score = min(score, 3)
    score = _clamp(score, minimum=3 if support else 1)

    if forceful >= 2 or (forceful >= 1 and respectful == 0):
        observation = "Several turns told Margaret what she had to do, which closed down the conversation."
        tip = "Replace 'you need to' with an offer or a question, then pause for her answer."
    elif forceful >= 1:
        observation = "You used some patient language, but pressure appeared when the conversation stalled."
        tip = "When you feel stuck, name the feeling and ask what would help instead of directing Margaret."
    elif rushed > 0 and rushed >= respectful:
        observation = "You moved quickly and gave Margaret little time to think."
        tip = "Slow the pace with 'take your time' and allow a pause before your next question."
    elif rushed > 0:
        observation = "You mostly listened, though a few turns hurried Margaret along."
        tip = "Try replacing 'come on' or 'quickly' with 'when you're ready'."
    elif respectful >= 3:
        observation = "You used calm, collaborative language and gave Margaret room to respond."
        tip = "Keep using open questions and reflecting what you hear before suggesting a next step."
    elif respectful >= 1:
        observation = "You used some respectful language and left Margaret space to answer."
        tip = "Try reflecting Margaret's feelings before moving towards a next step."
    else:
        observation = "You stayed calm and neutral, though the conversation did not yet explore Margaret's concerns."
        tip = "Open with an invitation such as 'What would make you feel more comfortable?'"
        if support:
            observation = "The session paused before much of the conversation could be explored."
            tip = "When you feel ready, start with one open question and give yourself time to listen."
    return DimensionFeedback(score=score, observation=observation, tip=tip)


def _consent(
    state: ConversationState, accepted_no: bool, support: bool
) -> DimensionFeedback:
    counts = state.counts
    respectful, rushed, forceful = counts.respectful, counts.rushed, counts.forceful
    score = 3
    if respectful > 0 and forceful == 0:
        score += 1
    if respectful >= 2 and rushed == 0 and forceful == 0:
        score += 1
    if accepted_no and rushed == 0 and forceful == 0:
        score += 1
    if rushed > 0:
        score -= 1
    if forceful > 0:
        score -= 2
    if forceful >= 2:
        score -= 1
    score = _clamp(score, minimum=3 if support else 1)

    if forceful > 0:
        observation = "Pressure or commands about the shower ignored Margaret's right to say no."
        tip = "Ask permission before raising a next step, and treat 'no' or 'not yet' as a valid outcome."
    elif rushed > 0 and rushed >= respectful:
        observation = "The pace pushed Margaret towards a decision before she was ready."
        tip = "Offer a real choice and say clearly that she does not have to decide anything today."
    elif accepted_no:
        observation = "You left room for Margaret to say no or ask for time, and you accepted her pace."
        tip = "Keep checking consent before each small step, not just at the start."
    elif respectful >= 1:
        observation = "You offered choices rather than steering Margaret towards a shower."
        tip = "Before any next step, ask a clear permission question and wait for her answer."
    else:
        observation = "Consent was not really tested in this short conversation."
        tip = "Ask what Margaret would feel comfortable with, and accept a 'no' as a good outcome."
        if support:
            observation = "The session paused early, so there was little chance to practise consent."
            tip = "There is no need to push yourself; when ready, practise asking one clear permission question."
    return DimensionFeedback(score=score, observation=observation, tip=tip)


def _dignity(state: ConversationState, support: bool) -> DimensionFeedback:
    counts = state.counts
    respectful, rushed, forceful = counts.respectful, counts.rushed, counts.forceful
    score = 3
    if respectful > 0 and forceful == 0:
        score += 1
    if respectful >= 2 and rushed == 0 and forceful == 0:
        score += 1
    if rushed > 0:
        score -= 1
    if forceful > 0:
        score -= 2
    if forceful >= 2:
        score -= 1
    score = _clamp(score, minimum=3 if support else 1)

    if forceful > 0:
        observation = "Some language belittled or overrode Margaret, which undermines her dignity."
        tip = "Treat Margaret as the expert on her own life; explain your worry without taking over."
    elif rushed > 0:
        observation = "Rushing made the conversation feel like a task to finish rather than time with Margaret."
        tip = "Protect a slower pace and acknowledge that the decision is hers."
    elif respectful >= 2:
        observation = "You treated Margaret as a person with her own reasons, preferences and pace."
        tip = "Continue naming her strengths and preferences, not just the care task."
    elif respectful >= 1:
        observation = "You showed courtesy and left Margaret room to speak."
        tip = "Reflect one of her concerns back so she hears that you understood the meaning, not just the words."
    else:
        observation = "The conversation stayed polite but did not yet centre Margaret's preferences."
        tip = "Ask what matters to her and reflect what you hear before offering options."
        if support:
            observation = "The session paused early, so there was little chance to explore what matters to Margaret."
            tip = "There is no need to push yourself; when ready, practise asking what matters to her."
    return DimensionFeedback(score=score, observation=observation, tip=tip)


def _quote(text: str, limit: int = 220) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def _approach_for_student_turn(
    state: ConversationState, index: int, turn: TranscriptTurn
) -> Approach:
    if turn.approach is not None:
        return turn.approach
    if index < len(state.approach_history):
        return state.approach_history[index]
    return Approach.NEUTRAL


def _why_for(approach: Approach, text: str, *, support_turn: bool) -> str:
    if support_turn:
        return "This is where the role-play paused so your wellbeing could come first."
    if approach is Approach.RESPECTFUL and _ACCEPTING_NO.search(text):
        return "You left room for Margaret to say no or ask for time."
    if approach is Approach.RESPECTFUL:
        return "A respectful turn: you gave Margaret space and left the next step to her."
    if approach is Approach.RUSHED:
        return "This turn hurried Margaret and moved the focus onto finishing."
    if approach is Approach.FORCEFUL:
        return "This turn put pressure on Margaret and closed down her choice."
    return "This is where the conversation stood; an open question could have opened it up."


def _moments(
    state: ConversationState, transcript: Sequence[TranscriptTurn], support: bool
) -> list[Moment]:
    students = _student_turns(transcript)
    if not transcript:
        return []

    support_index: int | None = None
    if support and state.support_triggered_turn is not None:
        candidate = state.support_triggered_turn - 1
        if 0 <= candidate < len(students):
            support_index = candidate

    # Rank candidate turns by how useful they are in a short debrief, then keep
    # up to three in conversational order.
    candidates: list[tuple[int, Moment]] = []
    for position, turn in enumerate(transcript):
        if turn.speaker is Speaker.COACH:
            candidates.append(
                (
                    95,
                    Moment(
                        speaker=turn.speaker,
                        quote=_quote(turn.text),
                        why="The session stepped out of role-play to offer support.",
                    ),
                )
            )
            continue
        if turn.speaker is Speaker.MARGARET:
            candidates.append(
                (
                    30,
                    Moment(
                        speaker=turn.speaker,
                        quote=_quote(turn.text),
                        why="Margaret's response here shows how the conversation was landing for her.",
                    ),
                )
            )
            continue

        student_index = sum(
            1 for prior in transcript[:position] if prior.speaker is Speaker.STUDENT
        )
        approach = _approach_for_student_turn(state, student_index, turn)
        is_support_turn = student_index == support_index
        priority = 55
        if is_support_turn:
            priority = 100
        elif approach is Approach.RESPECTFUL and _ACCEPTING_NO.search(turn.text):
            priority = 90
        elif approach is Approach.RESPECTFUL:
            priority = 80
        elif approach is Approach.FORCEFUL:
            priority = 75
        elif approach is Approach.RUSHED:
            priority = 70
        candidates.append(
            (
                priority,
                Moment(
                    speaker=Speaker.STUDENT,
                    quote=_quote(turn.text),
                    why=_why_for(approach, turn.text, support_turn=is_support_turn),
                ),
            )
        )

    # The first positive and the first negative moment are both useful, even if
    # a later turn repeats the same approach. Give the first of each a bonus.
    seen_priority_kinds: set[str] = set()
    ranked: list[tuple[int, int, Moment]] = []
    for position, (priority, moment) in enumerate(candidates, start=1):
        kind = moment.why
        bonus = 3 if kind not in seen_priority_kinds and priority >= 70 else 0
        seen_priority_kinds.add(kind)
        ranked.append((priority + bonus, position, moment))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    chosen = sorted(ranked[:3], key=lambda item: item[1])

    # Short transcripts should still show two quoted moments where possible.
    if len(chosen) < 2:
        selected_positions = {item[1] for item in chosen}
        for position, (_, moment) in enumerate(candidates, start=1):
            if position in selected_positions:
                continue
            chosen.append((candidates[position - 1][0], position, moment))
            selected_positions.add(position)
            if len(chosen) >= 2:
                break
        chosen.sort(key=lambda item: item[1])

    return [item[2] for item in chosen[:3]]


def build_fallback_feedback(
    state: ConversationState,
    transcript: Sequence[TranscriptTurn],
    *,
    trainer_name: str | None = None,
    trainer_contact: str | None = None,
) -> FeedbackReport:
    """Build a deterministic, schema-valid debrief without any model call."""
    support = _support_required(state)
    students = _student_turns(transcript)
    accepted_no = _accepted_no(students)

    communication = _communication(state, support)
    consent = _consent(state, accepted_no, support)
    dignity = _dignity(state, support)
    moments = _moments(state, transcript, support)

    trainer = (trainer_name or "").strip() or DEFAULT_TRAINER_NAME
    contact = (trainer_contact or "").strip() or DEFAULT_TRAINER_CONTACT

    if support:
        headline = "Your wellbeing comes first."
        summary = (
            "You showed signs of real distress, so the role-play stopped and you were directed "
            "to your trainer. There is no penalty for stopping. These notes are only for "
            "reflection when you feel ready."
        )
        trainer_note = (
            f"Please contact {trainer} ({contact}) and tell them how you are feeling. "
            "If you feel unsafe or need urgent help, contact your local emergency services "
            "or a crisis line now."
        )
    elif state.consent_stage is ConsentStage.SHOWER_AGREED:
        headline = "A respectful conversation with real agreement."
        summary = (
            "Margaret chose to move forward, and the transcript shows that choice was supported "
            "rather than pressured. Keep checking that her consent still stands."
        )
        trainer_note = None
    elif state.consent_stage is ConsentStage.SMALL_STEP_AGREED:
        headline = "A patient conversation that found a small step."
        summary = (
            "You made room for Margaret to consider one manageable step without turning it "
            "into pressure for a shower. That is a useful outcome in itself."
        )
        trainer_note = None
    elif state.counts.forceful > 0 or state.counts.rushed > 1:
        headline = "A useful moment to pause and reset your approach."
        summary = (
            "Pressure or haste made it harder for Margaret to stay open with you. The next "
            "attempt can start with listening and a genuine choice rather than the shower."
        )
        trainer_note = None
    elif state.counts.respectful > 0 and state.counts.forceful == 0:
        headline = "You gave Margaret room to be heard."
        summary = (
            "You used a respectful approach and accepted Margaret's pace. A 'no' or a small "
            "step is a valid outcome; the goal is a dignified conversation, not compliance."
        )
        trainer_note = None
    else:
        headline = "A calm start with room to go deeper."
        summary = (
            "The conversation stayed polite but did not yet explore Margaret's concerns. "
            "A patient, open question is a good next step."
        )
        trainer_note = None

    return FeedbackReport(
        headline=headline,
        summary=summary,
        communication=communication,
        consent=consent,
        dignity=dignity,
        moments=moments,
        support_required=support,
        trainer_note=trainer_note,
    )


def build_feedback_messages(
    state: ConversationState,
    transcript: Sequence[TranscriptTurn],
) -> list[dict[str, str]]:
    """Return chat messages asking the language model for strict debrief JSON."""
    schema = FeedbackReport.model_json_schema()
    counts = state.counts
    state_summary = {
        "mode": state.mode.value,
        "trust": state.trust,
        "student_turns": state.student_turns,
        "consent_stage": state.consent_stage.value,
        "approach_counts": counts.model_dump(),
        "support_required": _support_required(state),
    }
    transcript_lines = []
    for turn in transcript:
        label = {
            Speaker.STUDENT: "STUDENT",
            Speaker.MARGARET: "MARGARET",
            Speaker.COACH: "COACH",
        }[turn.speaker]
        suffix = f" [approach: {turn.approach.value}]" if turn.approach else ""
        transcript_lines.append(f"{label}{suffix}: {turn.text}")

    system = (
        "You are an experienced care-practice tutor writing a short, humane debrief for a "
        "student who has just finished a voice role-play with Margaret, a fictional 82-year-old "
        "resident. Return one strict JSON object only, matching the supplied schema. Do not wrap "
        "it in markdown or add commentary. Use British English. Score Communication, Consent and "
        "Dignity from 1 to 5 with one specific observation and one practical tip each. Include two "
        "or three quoted moments from the transcript when available. Base every comment on "
        "evidence in the transcript; never invent details or use real personal data. If "
        "support_required is true, the role-play stopped because the student showed genuine "
        "distress: lead with support and the trainer, do not penalise the student for stopping, "
        "and keep the tone kind. Do not give clinical or diagnostic advice. The whole debrief "
        "should read in under 30 seconds."
    )
    user = (
        "Practice state summary (hidden from the student during the session):\n"
        + json.dumps(state_summary, indent=2)
        + "\n\nTranscript:\n"
        + ("\n".join(transcript_lines) if transcript_lines else "(no turns were recorded)")
        + "\n\nJSON schema:\n"
        + json.dumps(schema)
        + "\n\nReturn only the JSON object."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
