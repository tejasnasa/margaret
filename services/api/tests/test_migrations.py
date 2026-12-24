from __future__ import annotations

from collections.abc import Callable
from subprocess import CompletedProcess

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

EXPECTED_TABLES = {"feedback", "sessions", "state_snapshots", "turns"}


async def _tables(database_url: str) -> set[str]:
    engine = create_async_engine(database_url, poolclass=None)
    try:
        async with engine.connect() as connection:
            names = await connection.run_sync(lambda sync: inspect(sync).get_table_names())
    finally:
        await engine.dispose()
    return set(names)


@pytest.mark.asyncio
async def test_migration_round_trip_on_a_fresh_database(
    fresh_database_url: str,
    run_migrations: Callable[..., CompletedProcess[str]],
) -> None:
    run_migrations(fresh_database_url, "upgrade", "head")

    tables = await _tables(fresh_database_url)
    assert tables >= EXPECTED_TABLES
    assert "alembic_version" in tables

    current = run_migrations(fresh_database_url, "current")
    assert "0001_initial" in current.stdout

    run_migrations(fresh_database_url, "downgrade", "base")
    tables = await _tables(fresh_database_url)
    assert tables.isdisjoint(EXPECTED_TABLES)

    run_migrations(fresh_database_url, "upgrade", "head")
    assert await _tables(fresh_database_url) >= EXPECTED_TABLES


@pytest.mark.asyncio
async def test_upgrade_head_is_repeatable(
    fresh_database_url: str,
    run_migrations: Callable[..., CompletedProcess[str]],
) -> None:
    run_migrations(fresh_database_url, "upgrade", "head")
    run_migrations(fresh_database_url, "upgrade", "head")

    engine = create_async_engine(fresh_database_url)
    try:
        async with engine.connect() as connection:
            version = await connection.scalar(text("SELECT version_num FROM alembic_version"))
    finally:
        await engine.dispose()
    assert version == "0001_initial"
