"""Worker command-line entry point."""

from __future__ import annotations

import signal
import sys
import threading
from collections.abc import Sequence

from margaret_core.config import load_settings


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    settings = load_settings()
    if "--check" in args:
        print(
            "Margaret worker configuration OK: "
            f"agent={settings.livekit_agent_name} livekit={settings.livekit_url}"
        )
        return 0
    if "--wait" in args:
        stop = threading.Event()

        def _handle(_signum: int, _frame: object) -> None:
            stop.set()

        signal.signal(signal.SIGINT, _handle)
        signal.signal(signal.SIGTERM, _handle)
        stop.wait()
        return 0
    print(
        "The voice worker entrypoint becomes available once the LiveKit agent is installed.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
