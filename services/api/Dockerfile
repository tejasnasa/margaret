FROM ghcr.io/astral-sh/uv:0.11.3 AS uv

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system margaret \
    && useradd --system --gid margaret --home-dir /app --create-home margaret

WORKDIR /app

COPY --from=uv /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
COPY packages/margaret_core/pyproject.toml packages/margaret_core/pyproject.toml
COPY packages/margaret_core/src packages/margaret_core/src
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY services/api/alembic.ini services/api/alembic.ini
COPY services/api/migrations services/api/migrations
COPY services/api/app services/api/app
COPY agent/pyproject.toml agent/pyproject.toml
COPY agent/margaret_agent agent/margaret_agent

RUN uv sync --frozen --no-dev --package margaret-api

USER margaret

EXPOSE 8000

CMD ["sh", "-c", "uv run --no-sync --package margaret-api alembic -c services/api/alembic.ini upgrade head && exec uv run --no-sync --package margaret-api uvicorn app.main:app --app-dir services/api --host 0.0.0.0 --port 8000"]
