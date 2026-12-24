"""HTTP client used by the voice worker for internal session persistence."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from margaret_core.config import Settings
from margaret_core.models import Approach, ConversationState, Speaker

logger = logging.getLogger(__name__)

Sleep = Callable[[float], Awaitable[None]]
_RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


class PersistenceError(RuntimeError):
    """Raised when the API cannot persist an event after the configured retries."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class AgentApiClient:
    """Small retrying client for the API's token-protected internal routes."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
        sleep: Sleep = asyncio.sleep,
        max_attempts: int = 3,
        retry_delay: float = 0.15,
        timeout: float = 2.0,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._settings = settings
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(timeout=httpx.Timeout(timeout))
        self._sleep = sleep
        self._max_attempts = max_attempts
        self._retry_delay = retry_delay

    async def __aenter__(self) -> AgentApiClient:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def append_turn(
        self,
        session_id: uuid.UUID | str,
        *,
        client_turn_id: str,
        speaker: Speaker,
        text: str,
        approach: Approach | None,
    ) -> dict[str, Any]:
        payload = {
            "client_turn_id": client_turn_id,
            "speaker": speaker.value,
            "text": text,
            "approach": approach.value if approach is not None else None,
        }
        return await self._request(
            "POST",
            f"/api/internal/sessions/{session_id}/turns",
            json=payload,
        )

    async def append_state(
        self,
        session_id: uuid.UUID | str,
        *,
        state: ConversationState,
        client_snapshot_id: str,
    ) -> dict[str, Any]:
        payload = {
            "state": state.model_dump(mode="json"),
            "client_snapshot_id": client_snapshot_id,
        }
        return await self._request(
            "POST",
            f"/api/internal/sessions/{session_id}/state",
            json=payload,
        )

    async def finish(
        self,
        session_id: uuid.UUID | str,
        *,
        reason: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/api/internal/sessions/{session_id}/finish",
            json={"reason": reason[:40]},
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any],
    ) -> dict[str, Any]:
        last_error: str = "request failed"
        last_status: int | None = None
        url = f"{self._settings.api_base_url.rstrip('/')}{path}"
        headers = {"X-Internal-Token": self._settings.internal_api_token}

        for attempt in range(self._max_attempts):
            try:
                response = await self._client.request(
                    method,
                    url,
                    json=json,
                    headers=headers,
                )
            except httpx.TransportError as exc:
                last_error = f"transport error: {exc}"
                last_status = None
            else:
                if response.is_success:
                    body = response.json()
                    if isinstance(body, dict):
                        return body
                    raise PersistenceError("API returned a non-object JSON response")
                last_status = response.status_code
                last_error = f"API returned {response.status_code}"
                if response.status_code not in _RETRYABLE_STATUS:
                    raise PersistenceError(last_error, status_code=response.status_code)

            if attempt + 1 < self._max_attempts:
                delay = self._retry_delay * (2**attempt)
                logger.warning(
                    "persistence request failed; retrying",
                    extra={
                        "method": method,
                        "path": path,
                        "attempt": attempt + 1,
                        "delay_seconds": delay,
                        "status_code": last_status,
                    },
                )
                await self._sleep(delay)

        raise PersistenceError(last_error, status_code=last_status)
