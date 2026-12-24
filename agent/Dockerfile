FROM ghcr.io/astral-sh/uv:0.11.3 AS uv

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_FROZEN=1 \
    UV_NO_SYNC=1 \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system margaret \
    && useradd --system --gid margaret --home-dir /app --create-home margaret

WORKDIR /app

COPY --from=uv /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
COPY packages/margaret_core/pyproject.toml packages/margaret_core/pyproject.toml
COPY packages/margaret_core/src packages/margaret_core/src
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY services/api/app services/api/app
COPY agent/pyproject.toml agent/pyproject.toml
COPY agent/margaret_agent agent/margaret_agent
COPY agent/agent.py agent/agent.py

RUN uv sync --frozen --no-dev --package margaret-agent

WORKDIR /app/agent

USER margaret

CMD ["uv", "run", "agent.py", "start"]
