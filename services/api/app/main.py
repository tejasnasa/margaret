"""FastAPI application entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from margaret_core.config import Settings, get_settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


def create_app(settings: Settings | None = None, *, engine: Any | None = None) -> FastAPI:
    resolved = settings or get_settings()
    database_engine = engine or create_async_engine(
        resolved.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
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

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Internal-Token"],
    )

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

    return application


app = create_app()
