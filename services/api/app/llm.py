"""OpenRouter debrief generation with a deterministic rubric fallback."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Literal

import httpx
from margaret_core.config import Settings
from margaret_core.feedback import build_fallback_feedback, build_feedback_messages
from margaret_core.models import ConversationState, FeedbackReport, TranscriptTurn
from pydantic import BaseModel

logger = logging.getLogger("margaret.feedback")

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_FEEDBACK_TIMEOUT = httpx.Timeout(25.0, connect=5.0)


class GeneratedFeedback(BaseModel):
    """A validated debrief and where it came from."""

    report: FeedbackReport
    source: Literal["llm", "fallback"] = "fallback"
    model: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0


def fallback_feedback(
    state: ConversationState,
    transcript: Sequence[TranscriptTurn],
    settings: Settings,
) -> GeneratedFeedback:
    report = build_fallback_feedback(
        state,
        transcript,
        trainer_name=settings.trainer_name,
        trainer_contact=settings.trainer_contact,
    )
    return GeneratedFeedback(report=report, source="fallback")


def _strip_fences(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = _FENCE.sub("", text).strip()
    return text


def _usage_int(payload: object, key: str) -> int:
    if not isinstance(payload, dict):
        return 0
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return max(0, value)


async def generate_feedback(
    state: ConversationState,
    transcript: Sequence[TranscriptTurn],
    settings: Settings,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> GeneratedFeedback:
    """Ask the LLM for structured debrief JSON, falling back on any failure."""
    fallback = fallback_feedback(state, transcript, settings)
    if not settings.has_openrouter_key:
        return fallback

    messages = build_feedback_messages(state, transcript)
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 1400,
        "response_format": {"type": "json_object"},
        "reasoning": {"effort": "none"},
    }
    referer = (settings.cors_origin_list or ["http://localhost:3000"])[0]
    headers = {
        "Authorization": f"Bearer {settings.require_openrouter()}",
        "Content-Type": "application/json",
        "HTTP-Referer": referer,
        "X-Title": "Margaret practice prototype",
    }

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient()
    try:
        response = await client.post(
            f"{settings.openrouter_base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=_FEEDBACK_TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
    except Exception as exc:
        logger.warning("Feedback LLM call failed (%s); using rubric fallback.", type(exc).__name__)
        return fallback
    finally:
        if owns_client:
            await client.aclose()

    try:
        choices = body["choices"]
        content = choices[0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty model content")
        report = FeedbackReport.model_validate_json(_strip_fences(content))
    except Exception as exc:
        logger.warning(
            "Feedback LLM output was invalid (%s); using rubric fallback.", type(exc).__name__
        )
        return fallback

    usage = body.get("usage") if isinstance(body, dict) else None
    return GeneratedFeedback(
        report=report,
        source="llm",
        model=settings.llm_model,
        prompt_tokens=_usage_int(usage, "prompt_tokens"),
        completion_tokens=_usage_int(usage, "completion_tokens"),
    )
