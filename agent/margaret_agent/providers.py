"""Provider construction for the Margaret voice worker."""

from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from typing import Any

from livekit.plugins import openai
from margaret_core.config import Settings

from margaret_agent.tts import OpenRouterTTS


@dataclass(frozen=True)
class ProviderBundle:
    """LiveKit-compatible STT, LLM and TTS instances."""

    stt: Any
    llm: Any
    tts: Any

    async def aclose(self) -> None:
        """Close provider-owned HTTP clients without masking shutdown errors."""
        components = (self.stt, self.llm, self.tts)
        results = await asyncio.gather(
            *(_close_component(component) for component in components),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, Exception):
                raise result


async def _close_component(component: Any) -> None:
    closer = getattr(component, "aclose", None)
    if closer is None:
        return
    result = closer()
    if inspect.isawaitable(result):
        await result


def build_providers(settings: Settings) -> ProviderBundle:
    """Create OpenRouter-backed STT, DeepSeek chat and HeyGen PCM speech clients.

    Construction is offline: no provider request is made until the session starts.
    """
    api_key = settings.require_openrouter()
    base_url = settings.openrouter_base_url
    site_url = settings.cors_origin_list[0] if settings.cors_origin_list else None

    stt = openai.STT(
        model=settings.stt_model,
        base_url=base_url,
        api_key=api_key,
        use_realtime=False,
    )
    llm = openai.LLM.with_openrouter(
        model=settings.llm_model,
        api_key=api_key,
        base_url=base_url,
        site_url=site_url,
        app_name="Margaret practice prototype",
    )
    tts = OpenRouterTTS(
        model=settings.tts_model,
        voice=settings.tts_voice,
        response_format=settings.tts_response_format,
        sample_rate=settings.tts_sample_rate,
        base_url=base_url,
        api_key=api_key,
    )
    return ProviderBundle(stt=stt, llm=llm, tts=tts)
