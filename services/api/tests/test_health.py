from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from app.main import create_app
from fastapi.testclient import TestClient
from margaret_core.config import Settings


class _Connection:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def execute(self, statement: Any) -> None:
        del statement
        if self.fail:
            raise ConnectionError("database offline")


class _Engine:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.disposed = False

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[_Connection]:
        yield _Connection(fail=self.fail)

    async def dispose(self) -> None:
        self.disposed = True


def _settings() -> Settings:
    return Settings(_env_file=None)


def test_health_is_liveness_only() -> None:
    engine = _Engine(fail=True)
    app = create_app(_settings(), engine=engine)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "margaret-api"}
    assert engine.disposed is True


def test_ready_reports_database_success() -> None:
    engine = _Engine()
    app = create_app(_settings(), engine=engine)

    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_ready_returns_503_when_database_is_unavailable() -> None:
    app = create_app(_settings(), engine=_Engine(fail=True))

    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "database unavailable"}


def test_cors_allows_the_configured_web_origin() -> None:
    app = create_app(_settings(), engine=_Engine())

    with TestClient(app) as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
