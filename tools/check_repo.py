"""Checks on the repository itself: personal paths, versions and lists.

Run `python -m tools.check_repo [base]`. With a base commit, changed plugins must have a new version.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Iterable

HOME_FOLDER = re.compile(r"(?<![\w.])(?:[A-Za-z]:[\\/]+Users|/home|/Users)[\\/]+([\w.-]+)")
PLACEHOLDERS = {"runner", "someone", "you"}
MANIFEST = ".claude-plugin/plugin.json"


def personal_paths(files: Iterable[Path]) -> list[str]:
    """Return every place that names someone's home folder."""
    problems: list[str] = []
    for file in files:
        try:
            lines = file.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(lines, 1):
            problems += [
                f"{file}:{number}: personal path {m[0]}"
                for m in HOME_FOLDER.finditer(line)
                if m[1].lower() not in PLACEHOLDERS
            ]
    return problems


def missing_bumps(root: Path, base: str) -> list[str]:
    """Return the plugins that changed since `base` without a new version or a changelog line."""
    changed = _git(root, "diff", "--name-only", "-z", base, "--", "plugins").split("\0")
    problems: list[str] = []
    for name in sorted({Path(p).parts[1] for p in changed if p}):
        manifest = root / "plugins" / name / MANIFEST
        if not manifest.exists():
            continue
        version = _version(manifest.read_text(encoding="utf-8"))
        old = _git(root, "show", f"{base}:plugins/{name}/{MANIFEST}", check=False)
        if old and _version(old) == version:
            problems.append(f"plugins/{name}: changed, but the version is still {version}")
        elif f"{name} {version}" not in (root / "CHANGELOG.md").read_text(encoding="utf-8"):
            problems.append(f'CHANGELOG.md: no line for "{name} {version}"')
    return problems


def unlisted(root: Path) -> list[str]:
    """Return plugins missing from the marketplace, and plugins and pieces missing from the README table."""
    market = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    listed = {p["source"] for p in market["plugins"]}
    readme = (root / "README.md").read_text(encoding="utf-8")
    problems: list[str] = []
    for folder in (*sorted((root / "plugins").iterdir()), *sorted((root / "pieces").iterdir())):
        where = f"{folder.parent.name}/{folder.name}"
        if folder.parent.name == "plugins" and f"./{where}" not in listed:
            problems.append(f"{where}: not in marketplace.json")
        elif f"| `{folder.name}`" not in readme:
            problems.append(f"{where}: not in the README table")
    return problems


def differing_copies(root: Path) -> list[str]:
    """Return files that plugins share by having a copy each, if the copies differ. Plugins can't import each other."""
    copies = sorted((root / "plugins").glob("*/hooks/shell.ts"))
    if len({p.read_text(encoding="utf-8") for p in copies}) > 1:
        return [f"{' and '.join(p.relative_to(root).as_posix() for p in copies)}: must be the same"]
    return []


def _version(manifest: str) -> str:
    return cast("str", json.loads(manifest)["version"])


def _git(root: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", *args], cwd=root, check=check, capture_output=True, encoding="utf-8")  # noqa: S603, S607
    return done.stdout if done.returncode == 0 else ""


def main() -> int:
    """Run the checks and print what they found."""
    root = Path(__file__).resolve().parent.parent
    names = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    problems = personal_paths(root / n for n in names if n and (root / n).is_file())
    problems += unlisted(root) + differing_copies(root)
    if len(sys.argv) > 1:
        problems += missing_bumps(root, sys.argv[1])
    print("\n".join(problems) or "Repository checks passed.")  # noqa: T201 - this is a command
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
