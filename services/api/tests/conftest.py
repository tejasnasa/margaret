from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
import pytest_asyncio
from app.main import create_app
from app.security import TokenBucketRateLimiter
from margaret_core.config import Settings
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

ROOT = Path(__file__).resolve().parents[3]
API_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = API_ROOT / "alembic.ini"

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://margaret:margaret@localhost:5433/margaret_test",
)
TEST_INTERNAL_TOKEN = "test-internal-token-0123456789abcdef"
TEST_TRAINER_NAME = "Dr Priya Shah"
TEST_TRAINER_CONTACT = "practice.support@example.invalid"

ClientFactory = Callable[..., Awaitable[httpx.AsyncClient]]


def _connection_parts(database_url: str) -> tuple[str, str, str, int, str]:
    url = make_url(database_url)
    name = url.database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"unsafe test database name: {name!r}")
    return (
        url.username or "",
        url.password or "",
        url.host or "localhost",
        url.port or 5432,
        name,
    )


async def recreate_database(database_url: str) -> None:
    user, password, host, port, name = _connection_parts(database_url)
    connection = await asyncpg.connect(
        user=user,
        password=password,
        host=host,
        port=port,
        database="postgres",
    )
    try:
        await connection.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = $1 AND pid <> pg_backend_pid()",
            name,
        )
        await connection.execute(f'DROP DATABASE IF EXISTS "{name}"')
        await connection.execute(f'CREATE DATABASE "{name}"')
    finally:
        await connection.close()


async def drop_database(database_url: str) -> None:
    user, password, host, port, name = _connection_parts(database_url)
    connection = await asyncpg.connect(
        user=user,
        password=password,
        host=host,
        port=port,
        database="postgres",
    )
    try:
        await connection.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = $1 AND pid <> pg_backend_pid()",
            name,
        )
        await connection.execute(f'DROP DATABASE IF EXISTS "{name}"')
    finally:
        await connection.close()


def run_alembic(database_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    env["APP_ENV"] = "test"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"alembic {' '.join(args)} failed ({result.returncode}):\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


@pytest.fixture
def run_migrations() -> Callable[..., subprocess.CompletedProcess[str]]:
    return run_alembic


@pytest.fixture(scope="session", autouse=True)
def configured_test_database() -> str:
    asyncio.run(recreate_database(TEST_DATABASE_URL))
    run_alembic(TEST_DATABASE_URL, "upgrade", "head")
    return TEST_DATABASE_URL


@pytest_asyncio.fixture
async def fresh_database_url() -> AsyncIterator[str]:
    base = make_url(TEST_DATABASE_URL)
    name = f"margaret_migration_{uuid.uuid4().hex[:12]}"
    fresh = base.set(database=name).render_as_string(hide_password=False)
    await recreate_database(fresh)
    try:
        yield fresh
    finally:
        await drop_database(fresh)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=TEST_DATABASE_URL,
        livekit_url="ws://livekit:7880",
        livekit_public_url="wss://public.example.test",
        livekit_api_key="test-livekit-key",
        livekit_api_secret="test-livekit-secret-0123456789abcdef",
        openrouter_api_key="",
        internal_api_token=TEST_INTERNAL_TOKEN,
        rate_limit_per_minute=1000,
        max_request_bytes=65536,
        trainer_name=TEST_TRAINER_NAME,
        trainer_contact=TEST_TRAINER_CONTACT,
    )


@pytest_asyncio.fixture
async def engine(settings: Settings, configured_test_database: str) -> AsyncIterator[AsyncEngine]:
    database_engine = create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )
    try:
        yield database_engine
    finally:
        await database_engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def clean_database(engine: AsyncEngine) -> AsyncIterator[None]:
    async with engine.begin() as connection:
        await connection.execute(
            text("TRUNCATE TABLE feedback, state_snapshots, turns, sessions CASCADE")
        )
    yield


@pytest_asyncio.fixture
async def session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@pytest_asyncio.fixture
async def client_factory(
    settings: Settings,
    engine: AsyncEngine,
) -> AsyncIterator[ClientFactory]:
    clients: list[httpx.AsyncClient] = []

    async def factory(
        *,
        app_settings: Settings | None = None,
        feedback_generator: Any | None = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
    ) -> httpx.AsyncClient:
        app = create_app(
            app_settings or settings,
            engine=engine,
            feedback_generator=feedback_generator,
            rate_limiter=rate_limiter,
        )
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        )
        clients.append(client)
        return client

    try:
        yield factory
    finally:
        for client in clients:
            await client.aclose()


@pytest_asyncio.fixture
async def client(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory()


@pytest.fixture
def internal_headers() -> dict[str, str]:
    return {"X-Internal-Token": TEST_INTERNAL_TOKEN}
