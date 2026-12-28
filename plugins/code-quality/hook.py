"""Entry point for the Claude Code hooks: `hook.py edit` and `hook.py stop`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _check_python() -> None:
    if sys.version_info < (3, 12):  # noqa: UP036 - people choose which Python runs this
        found = ".".join(map(str, sys.version_info[:2]))
        message = f"it needs Python 3.12 or later, not {found}. Set the plugin's python option to a newer one"
        raise RuntimeError(message)


def main() -> None:
    """Read the event, run the mode and print its answer. Never fail: that would block work."""
    try:
        _check_python()
        from cq import modes  # noqa: PLC0415 - an import error must be caught too
        from cq.data import as_dict, parse  # noqa: PLC0415
        from cq.settings import Settings  # noqa: PLC0415

        event = as_dict(parse(sys.stdin.buffer.read().decode()))
        mode = modes.on_stop if sys.argv[1:] == ["stop"] else modes.on_edit
        out = mode(event, Settings.from_environment())
    except Exception as e:  # noqa: BLE001 - see the docstring
        out = {"systemMessage": f"Code quality hook failed: {type(e).__name__}: {e}"}
    sys.stdout.buffer.write(json.dumps(out).encode())


if __name__ == "__main__":
    main()
