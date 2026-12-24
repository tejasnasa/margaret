"""Internal auth, per-IP token bucket and client address helpers."""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Header, HTTPException, Request, status
from margaret_core.config import Settings


@dataclass
class _Bucket:
    tokens: float
    updated_at: float


class TokenBucketRateLimiter:
    """Small in-memory token bucket keyed by an arbitrary string.

    Each key starts with ``burst`` tokens; one request spends one token and
    tokens refill at ``rate_per_minute / 60`` per second.
    """

    def __init__(
        self,
        rate_per_minute: int,
        *,
        burst: int | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if rate_per_minute <= 0:
            raise ValueError("rate_per_minute must be positive")
        capacity = burst if burst is not None else rate_per_minute
        if capacity < 1:
            raise ValueError("burst must be at least 1")
        self.rate_per_second = rate_per_minute / 60.0
        self.capacity = float(capacity)
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, _Bucket] = {}

    def allow(self, key: str) -> tuple[bool, float]:
        """Return ``(allowed, retry_after_seconds)`` for one request."""
        now = self._clock()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self.capacity, updated_at=now)
                self._buckets[key] = bucket
            elapsed = max(0.0, now - bucket.updated_at)
            bucket.tokens = min(self.capacity, bucket.tokens + elapsed * self.rate_per_second)
            bucket.updated_at = now
            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return True, 0.0
            retry_after = (1.0 - bucket.tokens) / self.rate_per_second
            return False, retry_after


def client_ip(request: Request) -> str:
    """Best-effort client address for local rate limiting.

    The local stack talks to the API directly. Before public hosting, place a
    trusted proxy in front and resolve the real client address there.
    """
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def check_rate_limit(request: Request, bucket: str) -> None:
    limiter: TokenBucketRateLimiter = request.app.state.rate_limiter
    allowed, retry_after = limiter.allow(f"{bucket}:{client_ip(request)}")
    if not allowed:
        headers = {"Retry-After": str(max(1, int(retry_after + 0.999)))}
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate limit exceeded",
            headers=headers,
        )


async def verify_internal_token(
    request: Request,
    x_internal_token: Annotated[str | None, Header(alias="X-Internal-Token")] = None,
) -> None:
    """Protect agent-only routes with a constant-time shared-secret check."""
    settings: Settings = request.app.state.settings
    expected = settings.internal_api_token
    if (
        not x_internal_token
        or not expected
        or not secrets.compare_digest(x_internal_token, expected)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid internal token",
            headers={"WWW-Authenticate": "X-Internal-Token"},
        )
