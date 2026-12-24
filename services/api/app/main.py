"""FastAPI application entry point."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from margaret_core.config import Settings, get_settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.responses import JSONResponse, Response

from app.demo import build_demo_payload
from app.llm import generate_feedback
from app.routers import internal, sessions
from app.security import TokenBucketRateLimiter

logger = logging.getLogger("margaret.api")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _configure_logging(level: str) -> None:
    package_logger = logging.getLogger("margaret")
    package_logger.setLevel(getattr(logging, level, logging.INFO))
    if not any(handler.get_name() == "margaret-json" for handler in package_logger.handlers):
        handler = logging.StreamHandler()
        handler.set_name("margaret-json")
        handler.setFormatter(logging.Formatter("%(message)s"))
        package_logger.addHandler(handler)
    package_logger.propagate = False


def _request_id(incoming: str | None) -> str:
    candidate = (incoming or "").strip()
    if candidate and _REQUEST_ID_PATTERN.fullmatch(candidate):
        return candidate
    return uuid.uuid4().hex


def create_app(
    settings: Settings | None = None,
    *,
    engine: Any | None = None,
    feedback_generator: Callable[..., Awaitable[Any]] | None = None,
    rate_limiter: TokenBucketRateLimiter | None = None,
) -> FastAPI:
    resolved = settings or get_settings()
    _configure_logging(resolved.log_level)

    database_engine = engine or create_async_engine(
        resolved.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )
    session_factory = async_sessionmaker(
        database_engine,
        expire_on_commit=False,
        autoflush=False,
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        yield
        await application.state.engine.dispose()

    application = FastAPI(
        title="Margaret API",
        version="0.1.0",
        description="Practice-session API for the Margaret voice role-play.",
        lifespan=lifespan,
    )
    application.state.settings = resolved
    application.state.engine = database_engine
    application.state.session_factory = session_factory
    application.state.feedback_generator = feedback_generator or generate_feedback
    application.state.rate_limiter = rate_limiter or TokenBucketRateLimiter(
        resolved.rate_limit_per_minute
    )

    @application.middleware("http")
    async def request_context(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = _request_id(request.headers.get("X-Request-ID"))
        started = time.perf_counter()
        status_code = 500
        try:
            if request.method in {"POST", "PUT", "PATCH"}:
                body = await request.body()
                if len(body) > resolved.max_request_bytes:
                    response: Response = JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={"detail": "request body too large"},
                    )
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
            status_code = response.status_code
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.exception(
                json.dumps(
                    {
                        "event": "request_failed",
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": 500,
                        "duration_ms": duration_ms,
                    },
                    separators=(",", ":"),
                )
            )
            raise
        response.headers["X-Request-ID"] = request_id
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            json.dumps(
                {
                    "event": "request_completed",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
                separators=(",", ":"),
            )
        )
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Internal-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    application.include_router(sessions.router)
    application.include_router(internal.router)

    @application.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "margaret-api"}

    @application.get("/ready", tags=["system"])
    async def ready() -> dict[str, str]:
        try:
            async with application.state.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="database unavailable",
            ) from exc
        return {"status": "ready", "database": "ok"}

    @application.get("/api/demo", tags=["demo"])
    async def demo() -> dict[str, Any]:
        return build_demo_payload(resolved.trainer_name, resolved.trainer_contact)

    return application


app = create_app()
