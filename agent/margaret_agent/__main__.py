"""Worker command-line entry point."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from livekit.agents import cli
from margaret_core.config import load_settings

from margaret_agent.runtime import build_server, validate_agent_name


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    settings = load_settings()
    agent_name = validate_agent_name(settings.livekit_agent_name)
    if "--check" in args:
        print(
            f"Margaret worker configuration OK: agent={agent_name} livekit={settings.livekit_url}"
        )
        return 0

    server = build_server(settings)
    if argv is not None:
        sys.argv = [sys.argv[0], *args]
    cli.run_app(server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
