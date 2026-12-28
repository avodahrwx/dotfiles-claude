"""Installs everything into a temporary Claude folder, takes it out again and compares.

It uses the real `claude` program, and never touches your own Claude folder.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINE = {"verbose": False, "permissions": {"deny": ["Read(~/.ssh/**)"]}}


def setup(claude: Path, wanted: Path) -> str:
    """Make the folder match the list, and return what the script said."""
    argv = [sys.executable, ROOT / "setup-claude.py", "apply", wanted, "--claude-dir", claude]
    env = os.environ | {"CLAUDE_CONFIG_DIR": str(claude), "PYTHONUTF8": "1"}
    done = subprocess.run(argv, env=env, capture_output=True, encoding="utf-8", timeout=120, check=False)  # noqa: S603
    if done.returncode:
        sys.exit(f"setup-claude.py failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def expect(what: str, *, ok: bool) -> None:
    """Report one result, and stop if it's bad."""
    print(f"{'ok' if ok else 'FAILED'}: {what}")  # noqa: T201 - this is a command
    if not ok:
        sys.exit(1)


def main() -> None:
    """Run the whole round."""
    pieces = sorted(p.name for p in (ROOT / "pieces").iterdir())
    plugins = sorted(p.name for p in (ROOT / "plugins").iterdir())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        claude = Path(temp) / "claude folder"
        claude.mkdir()
        settings = claude / "settings.json"
        settings.write_text(json.dumps(MINE), encoding="utf-8")
        wanted = Path(temp) / "list.toml"
        market = f"[marketplaces]\navodahrwx = {json.dumps(ROOT.as_posix())}\n"
        # From the bundle straight to single plugins: removing the bundle must not take them along.
        for names in (["everything"], [p for p in plugins if p != "everything"]):
            ids = json.dumps([f"{n}@avodahrwx" for n in names])
            wanted.write_text(f"pieces = {json.dumps(pieces)}\nplugins = {ids}\n{market}", encoding="utf-8")
            said = setup(claude, wanted)
            now = json.loads(settings.read_text(encoding="utf-8"))
            expected = set(plugins if names == ["everything"] else names)
            expect(f"{', '.join(names)}: every plugin is on", ok=_on(now) >= expected)
            expect(
                f"Python was found\n{said}" if "can't start Python" in said else "Python was found",
                ok="can't start Python" not in said,
            )
            expect("a second run changes nothing", ok="Nothing to change" in setup(claude, wanted))
        wanted.write_text("", encoding="utf-8")
        setup(claude, wanted)
        left = {k: v for k, v in json.loads(settings.read_text(encoding="utf-8")).items() if v != {}}
        expect("without a list, the settings are as before", ok=left == MINE)
        expect("no rules are left", ok=not list(claude.glob("rules/*")))


def _on(settings: dict[str, dict[str, bool]]) -> set[str]:
    return {name.split("@")[0] for name, on in settings.get("enabledPlugins", {}).items() if on}


if __name__ == "__main__":
    main()
