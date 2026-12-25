from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRET_PATTERNS = (
    re.compile(r"sk-or-v1-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{32,}"),
)
TEXT_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".mjs",
    ".css",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".md",
    ".txt",
    ".lock",
    ".example",
    ".ini",
    ".html",
}
SKIP_PARTS = {
    ".git",
    "node_modules",
    ".next",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "test-results",
    "playwright-report",
}


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_existing_dockerfiles_are_non_root_and_copy_no_secrets() -> None:
    api = _read("services/api/Dockerfile")
    agent = _read("agent/Dockerfile")

    for content in (api, agent):
        user_lines = [line.strip() for line in content.splitlines() if line.strip().startswith("USER ")]
        assert user_lines and user_lines[-1] == "USER margaret"
        assert "uv sync --frozen --no-dev" in content
        assert not re.search(r"(?im)^(ARG|ENV)\s+.*(KEY|SECRET|TOKEN)=", content)

    assert "alembic" in api and "upgrade head" in api
    assert "agent.py" in agent and "start" in agent


def test_local_compose_has_services_and_health_checks() -> None:
    compose = _read("docker-compose.yml")

    for service in ("postgres", "livekit", "api", "agent"):
        assert f"  {service}:\n" in compose
    assert compose.count("healthcheck:") >= 3
    assert "OPENROUTER_API_KEY: ${OPENROUTER_API_KEY:-}" in compose
    assert "condition: service_healthy" in compose
    assert "${POSTGRES_PORT:-5433}:5432" in compose
    assert "command: --dev --bind 0.0.0.0 --node-ip ${LIVEKIT_NODE_IP:-127.0.0.1}" in compose


def test_agent_livekit_toml_uses_empty_placeholders() -> None:
    toml = _read("agent/livekit.toml")

    assert 'subdomain = ""' in toml
    assert 'id = ""' in toml


def test_env_example_has_no_live_key_and_gitignore_excludes_local_env() -> None:
    env_example = _read(".env.example")
    gitignore = _read(".gitignore")

    assert "OPENROUTER_API_KEY=\n" in env_example
    assert not any(pattern.search(env_example) for pattern in SECRET_PATTERNS)
    assert ".env\n" in gitignore
    assert "!.env.example" in gitignore
    assert ".env.*" in gitignore


def test_repository_contains_no_provider_key_material() -> None:
    offenders: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if any(part in SKIP_PARTS for part in relative.parts):
            continue
        if path.name.startswith(".env") and path.name != ".env.example":
            continue
        if path.suffix not in TEXT_SUFFIXES and path.name not in {
            ".env.example",
            ".gitignore",
            ".dockerignore",
            ".editorconfig",
        }:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{relative}: {pattern.pattern}")

    assert offenders == []


def test_required_docs_are_present() -> None:
    for relative in (
        "README.md",
        "DESIGN_NOTE.md",
        "docs/qa-report.md",
        "docs/cost-model.md",
    ):
        path = ROOT / relative
        assert path.is_file(), f"missing {relative}"
        assert path.read_text(encoding="utf-8").strip(), f"empty {relative}"
