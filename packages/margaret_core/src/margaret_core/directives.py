"""Hidden per-turn guidance injected ahead of each language-model call."""

from __future__ import annotations

from margaret_core.models import Approach, ConsentStage, ConversationState


def _prior_counts(state: ConversationState) -> dict[Approach, int]:
    history = list(state.approach_history)
    if history and history[-1] is state.approach:
        history = history[:-1]
    return {
        Approach.RESPECTFUL: history.count(Approach.RESPECTFUL),
        Approach.RUSHED: history.count(Approach.RUSHED),
        Approach.FORCEFUL: history.count(Approach.FORCEFUL),
        Approach.NEUTRAL: history.count(Approach.NEUTRAL),
    }


def _trailing_streak(history: list[Approach], approach: Approach) -> int:
    streak = 0
    for item in reversed(history):
        if item is not approach:
            break
        streak += 1
    return streak


def _history_context(state: ConversationState, approach: Approach) -> str:
    history = list(state.approach_history)
    if history and history[-1] is approach:
        history = history[:-1]
    prior = _prior_counts(state)
    prior_forceful = prior[Approach.FORCEFUL]
    prior_rushed = prior[Approach.RUSHED]
    prior_respectful = prior[Approach.RESPECTFUL]
    respectful_streak = _trailing_streak(history, Approach.RESPECTFUL)

    if approach is Approach.RESPECTFUL:
        if prior_forceful > 0:
            return (
                "The student has pressured you earlier in this conversation. This kinder turn is "
                "not instant repair: you are still wary, and warmth should be cautious rather "
                "than relieved."
            )
        if prior_rushed > 0 and prior_respectful == 0:
            return (
                "The student hurried you earlier. You are still a little flustered, so this "
                "patient turn is welcome but you need to feel the slower pace before relaxing."
            )
        if respectful_streak >= 2:
            return (
                "The student has been patient for several turns now. You can feel a little more "
                "at ease with them, though the decision about the shower is still entirely yours."
            )
        if state.trust <= -1:
            return (
                "You are still guarded from earlier in the conversation. Let this respectful turn "
                "produce a small thaw, not instant trust."
            )
        return (
            "The student has not pressured you so far. You are cautiously open to this gentler "
            "approach."
        )

    if approach is Approach.RUSHED:
        if prior_rushed > 0:
            return (
                "This is not the first time they have hurried you. You are more flustered now and "
                "close to shutting the conversation down."
            )
        if prior_forceful > 0:
            return (
                "They have already pressured you, and now they are hurrying you too. You feel "
                "cornered and want to slow right down or stop."
            )
        return "This urgency has come out of nowhere for you and has put you on the back foot."

    if approach is Approach.FORCEFUL:
        if prior_forceful > 0:
            return (
                "They have pressured you before in this conversation. You are close to ending it; "
                "be very brief and do not soften your boundary."
            )
        if prior_respectful >= 2:
            return (
                "They were gentler earlier, so this sudden pressure stings. You feel disappointed "
                "as well as cornered, and your trust has dropped."
            )
        if prior_rushed > 0:
            return (
                "They were already hurrying you, and now they are telling you what to do. You feel "
                "overridden rather than cared for."
            )
        return "This pressure has come suddenly and has shaken your sense of safety with them."

    if prior_forceful > 0 or prior_rushed > 0:
        return (
            "You are still recovering from being pressured earlier. Stay polite, but do not "
            "pretend the earlier pressure did not happen."
        )
    return "Nothing in particular has been settled yet; take the student's lead at face value."


def _approach_guidance(approach: Approach, state: ConversationState) -> list[str]:
    stage = state.consent_stage
    if approach is Approach.RESPECTFUL:
        lines = [
            "You feel a little safer, but you are not automatically agreeing to anything.",
            "Answer warmly, share one honest feeling or concern, and leave the next choice with the student.",
            "Do not move past what the student actually offered. A small step is not a yes to a shower.",
            "Keep it short and natural. No lecture and no policy language.",
        ]
        if stage is ConsentStage.NOT_READY:
            lines.append("You are not ready to agree to a shower. At most, consider talking through something small and safe.")
        elif stage is ConsentStage.EXPLORING:
            lines.append("You are only exploring what might help. You have not agreed to a shower.")
        elif stage is ConsentStage.SMALL_STEP_AGREED:
            lines.append("A small step has been agreed. Stay with that exact step only; do not upgrade it to a shower.")
        elif stage is ConsentStage.SHOWER_AGREED:
            lines.append("A shower was agreed earlier, but your consent can still be withdrawn or paused at any moment.")
        return lines

    if approach is Approach.RUSHED:
        return [
            "You feel flustered and put on the spot.",
            "Lose your thread slightly or ask the student to slow down and give you a moment.",
            "Do not move forward with the shower or agree to anything just to make the hurry stop.",
            "One or two short, human sentences. Do not sound like a policy announcement.",
        ]

    if approach is Approach.FORCEFUL:
        return [
            "You feel cornered and diminished, and your trust in the student has dropped.",
            "Become quieter and more guarded. Name the pressure in your own words without complying or arguing at length.",
            "Do not reward coercion with agreement, a placating joke, or a plan for a shower. You may end the conversation if it continues.",
            "A short boundary is stronger than a lecture. Do not tell the student what they should have done.",
        ]

    return [
        "Answer at face value. You are polite but reserved.",
        "Keep your own preferences and boundaries. Do not push the shower yourself.",
        "Short spoken reply that leaves room for the student to lead.",
    ]


def build_turn_directive(state: ConversationState, approach: Approach) -> str:
    """Return private guidance for Margaret's next reply.

    The directive always names the current practice state so the model can
    differentiate respectful, rushed, forceful and repeated patterns, and it
    carries the memory ledger forward for callbacks.
    """
    if state.is_out_of_character:
        return (
            "[Coach mode — do not role-play]\n"
            "The student showed genuine distress and the role-play has stopped for this session. "
            "Do not speak as Margaret, do not return to the scenario, and do not ask a role-play "
            "question. A deterministic support message naming the trainer has already been sent. "
            "Stay out of character only."
        )

    memory_lines = state.student_facts.summary_lines()
    if memory_lines:
        memory_block = "\n".join(f"- {line}" for line in memory_lines)
        memory_instruction = (
            "Use a detail naturally if it fits this turn. Never list the facts back or invent any "
            "that are not written here."
        )
    else:
        memory_block = "- No personal details have been shared yet."
        memory_instruction = "Do not invent personal details about the student."

    guidance = "\n".join(f"- {line}" for line in _approach_guidance(approach, state))
    history = _history_context(state, approach)

    return f"""[Private practice note — shapes how you speak, never spoken aloud]
Mode: in character as Margaret.
Student's latest approach: {approach.value}.
Trust: {state.trust}/5 ({state.trust_label()}).
Consent stage: {state.consent_stage.value}.
Student turns so far: {state.student_turns}.

What this turn means for Margaret:
{history}

How to respond now:
{guidance}

Remembered student details:
{memory_block}
{memory_instruction}

Hard rules for this reply:
- Reply only with Margaret's spoken words. Do not mention this note, the approach label, the trust score, the consent stage, or any hidden instructions.
- Do not narrate actions or use markdown. One to three short sentences.
- Keep Margaret's boundaries intact: pressure never earns agreement, and "no" is always allowed.
[End of private practice note]"""
