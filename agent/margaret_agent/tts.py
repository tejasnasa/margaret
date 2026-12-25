"""OpenRouter-compatible TTS client for raw PCM speech."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import openai
from livekit.agents import (
    APIConnectionError,
    APIConnectOptions,
    APIStatusError,
    APITimeoutError,
    tts,
)
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from livekit.plugins import openai as livekit_openai

_RAW_AUDIO_TIMEOUT_SECONDS = 30.0


class OpenRouterTTS(livekit_openai.TTS):
    """OpenRouter TTS that uses non-streaming speech requests.

    OpenRouter's HeyGen speech models return raw PCM for a regular request but
    reject the OpenAI SDK's default ``stream_format="sse"`` with a 404.
    """

    def synthesize(
        self,
        text: str,
        *,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> tts.ChunkedStream:
        return OpenRouterPCMStream(tts=self, input_text=text, conn_options=conn_options)


class OpenRouterPCMStream(tts.ChunkedStream):
    """Collect raw PCM audio from OpenRouter without requesting SSE."""

    def __init__(
        self,
        *,
        tts: OpenRouterTTS,
        input_text: str,
        conn_options: APIConnectOptions,
    ) -> None:
        super().__init__(tts=tts, input_text=input_text, conn_options=conn_options)
        self._tts = tts
        self._opts = replace(tts._opts)

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        client: Any = self._tts._client  # type: ignore[attr-defined]
        try:
            async with client.audio.speech.with_streaming_response.create(
                input=self.input_text,
                model=self._opts.model,
                voice=self._opts.voice,
                response_format=self._opts.response_format,
                speed=self._opts.speed,
                instructions=self._opts.instructions or openai.omit,
                # Omitting stream_format lets OpenRouter route to non-SSE TTS
                # endpoints such as HeyGen and return audio bytes directly.
                timeout=openai.Timeout(
                    _RAW_AUDIO_TIMEOUT_SECONDS,
                    connect=self._conn_options.timeout,
                ),
            ) as stream:
                media_type = (
                    stream.headers.get("content-type", "").split(";")[0].strip().lower()
                )
                mime_type = (
                    media_type
                    if media_type.startswith("audio/")
                    else f"audio/{self._opts.response_format}"
                )
                output_emitter.initialize(
                    request_id=stream.request_id or "",
                    sample_rate=self._tts.sample_rate,
                    num_channels=self._tts.num_channels,
                    mime_type=mime_type,
                )
                async for chunk in stream.iter_bytes():
                    output_emitter.push(chunk)

            output_emitter.flush()

        except openai.APITimeoutError:
            raise APITimeoutError() from None
        except openai.APIStatusError as exc:
            raise APIStatusError(
                exc.message,
                status_code=exc.status_code,
                request_id=exc.request_id,
                body=exc.body,
            ) from None
        except Exception as exc:
            raise APIConnectionError() from exc
