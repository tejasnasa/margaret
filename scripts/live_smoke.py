"""Opt-in live smoke check for the three OpenRouter providers.

This is the only script that contacts paid providers. It is never imported by
the API, worker or tests. Run it manually after setting ``OPENROUTER_API_KEY``
in your local ``.env.local`` or ``.env``:

    uv run python scripts/live_smoke.py

It sends one short synthetic audio clip to STT, one tiny chat request to the
configured LLM and one short phrase to TTS. The key is read from settings and
is never printed. If the key is absent the script exits with code 2 and makes
no network request.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import wave
from pathlib import Path
from typing import Any

import httpx
from margaret_core.config import ConfigurationError, Settings, load_settings

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STT_FIXTURE = ROOT / "apps" / "web" / "public" / "demo" / "main-t2.mp3"
SMOKE_PHRASE = "Hello, I'm Margaret. Take your time."
TIMEOUT_SECONDS = 45.0


def _silent_wav(seconds: float = 1.0, rate: int = 16_000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(seconds * rate))
    return buffer.getvalue()


def _stt_fixture(fixture_path: Path | None) -> tuple[bytes, str, str]:
    path = fixture_path or DEFAULT_STT_FIXTURE
    if path.is_file():
        return path.read_bytes(), path.name, "audio/mpeg"
    return _silent_wav(), "smoke-silence.wav", "audio/wav"


def run_live_smoke(
    settings: Settings,
    *,
    client: httpx.Client | None = None,
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    """Run one STT, LLM and TTS call and return a sanitised result summary."""
    if not settings.has_openrouter_key:
        return {
            "status": "pending",
            "reason": (
                "OPENROUTER_API_KEY is not set. Add it to .env (or the process environment) "
                "and rerun; no provider request was made."
            ),
        }

    owns_client = client is None
    http = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    audio, filename, content_type = _stt_fixture(fixture_path)
    base_url = settings.openrouter_base_url
    headers = {
        "Authorization": f"Bearer {settings.require_openrouter()}",
        "HTTP-Referer": settings.cors_origin_list[0] if settings.cors_origin_list else "",
        "X-Title": "Margaret practice prototype live smoke",
    }

    try:
        stt_response = http.post(
            f"{base_url}/audio/transcriptions",
            headers=headers,
            data={"model": settings.stt_model},
            files={"file": (filename, audio, content_type)},
        )
        stt_response.raise_for_status()
        stt_payload = stt_response.json()
        transcript = stt_payload.get("text") if isinstance(stt_payload, dict) else None
        if not isinstance(transcript, str) or not transcript.strip():
            raise ValueError("STT returned no transcript text")

        llm_response = http.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json={
                "model": settings.llm_model,
                "messages": [
                    {
                        "role": "user",
                        "content": "Reply with the single word: ready",
                    }
                ],
                "max_tokens": 8,
                "temperature": 0,
                "reasoning": {"effort": "none"},
            },
        )
        llm_response.raise_for_status()
        llm_payload = llm_response.json()
        try:
            llm_text = llm_payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("LLM response did not include message content") from exc
        if not isinstance(llm_text, str) or not llm_text.strip():
            raise ValueError("LLM returned an empty message")

        tts_response = http.post(
            f"{base_url}/audio/speech",
            headers=headers,
            json={
                "model": settings.tts_model,
                "voice": settings.tts_voice,
                "input": SMOKE_PHRASE,
                "response_format": settings.tts_response_format,
            },
        )
        tts_response.raise_for_status()
        audio_bytes = tts_response.content
        if not audio_bytes:
            raise ValueError("TTS returned empty audio")
    except (httpx.HTTPError, ValueError) as exc:
        response = getattr(exc, "response", None)
        status_code = response.status_code if response is not None else None
        return {
            "status": "failed",
            "error_type": type(exc).__name__,
            "provider_status": status_code,
            "reason": "A provider request failed. Check the key, credits and model availability.",
        }
    finally:
        if owns_client:
            http.close()

    return {
        "status": "ok",
        "models": {
            "stt": settings.stt_model,
            "llm": settings.llm_model,
            "tts": settings.tts_model,
        },
        "stt": {
            "transcript_chars": len(transcript.strip()),
            "fixture": filename,
        },
        "llm": {"reply_chars": len(llm_text.strip())},
        "tts": {
            "bytes": len(audio_bytes),
            "format": settings.tts_response_format,
            "voice": settings.tts_voice,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an opt-in live OpenRouter smoke check")
    parser.add_argument("--json", action="store_true", help="Print the summary as JSON.")
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    result = run_live_smoke(settings)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Live provider smoke: {result['status']}")
        if result["status"] == "pending":
            print(result["reason"])
        elif result["status"] == "failed":
            print(
                f"{result['reason']} ({result['error_type']}"
                f"{', HTTP ' + str(result['provider_status']) if result['provider_status'] else ''})"
            )
        else:
            print(
                json.dumps(
                    {"models": result["models"], "stt": result["stt"], "llm": result["llm"], "tts": result["tts"]},
                    indent=2,
                )
            )

    if result["status"] == "ok":
        return 0
    if result["status"] == "pending":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
