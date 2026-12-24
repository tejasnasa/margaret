from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path

from margaret_agent import __version__
from margaret_agent.__main__ import main

AGENT_ROOT = Path(__file__).resolve().parents[1]


def test_package_exports_version() -> None:
    assert __version__ == "0.1.0"


def test_check_command_loads_configuration() -> None:
    assert main(["--check"]) == 0


def test_agent_entrypoint_imports_without_starting_worker() -> None:
    entrypoint_path = AGENT_ROOT / "agent.py"
    spec = importlib.util.spec_from_file_location("margaret_worker_entry", entrypoint_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)


def test_dockerfile_uses_non_root_user_and_agent_start_command() -> None:
    dockerfile = (AGENT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "USER margaret" in dockerfile
    assert 'CMD ["uv", "run", "agent.py", "start"]' in dockerfile
    assert "COPY agent/agent.py agent/agent.py" in dockerfile
    assert "OPENROUTER_API_KEY" not in dockerfile
    assert "LIVEKIT_API_SECRET" not in dockerfile
    assert "COPY . ." not in dockerfile


def test_livekit_cloud_metadata_has_expected_sections() -> None:
    metadata_path = AGENT_ROOT / "livekit.toml"
    with metadata_path.open("rb") as handle:
        metadata = tomllib.load(handle)
    assert metadata["project"]["subdomain"] == ""
    assert metadata["agent"]["id"] == ""
