"""Reads the saved list and the pieces it names."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, cast

from setup_claude.files import SetupError, read_json

if TYPE_CHECKING:
    from setup_claude.merge import Json

NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass
class Wanted:
    """What a computer should have."""

    pieces: list[str] = field(default_factory=list)
    plugins: list[str] = field(default_factory=list)
    auto_update: list[str] = field(default_factory=list)
    marketplaces: dict[str, str] = field(default_factory=dict)
    skills: dict[str, str] = field(default_factory=dict)
    options: dict[str, dict[str, object]] = field(default_factory=dict)


@dataclass(frozen=True)
class Piece:
    """A rule, some settings, or both."""

    name: str
    rule: bytes | None
    settings: Json
    systems: tuple[str, ...]


def read_list(file: Path) -> Wanted:
    """Read the list, and name any mistake in it."""
    try:
        data = tomllib.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        msg = f"{file.name} can't be read: {e}"
        raise SetupError(msg) from e
    wanted = Wanted()
    for key, value in data.items():
        if not hasattr(wanted, key):
            msg = f"{file.name}: there's no setting called {key}."
            raise SetupError(msg)
        if isinstance(getattr(wanted, key), list):
            ok = isinstance(value, list) and all(isinstance(x, str) for x in value)
            kind = "a list of names"
        else:
            inner = dict if key == "options" else str
            ok = isinstance(value, dict) and all(isinstance(x, inner) for x in value.values())
            kind = "a table"
        if not ok:
            msg = f"{file.name}: {key} must be {kind}."
            raise SetupError(msg)
        setattr(wanted, key, value)
    for plugin in (*wanted.plugins, *wanted.options):
        if plugin.count("@") != 1:
            msg = f"{file.name}: write {plugin} as name@marketplace."
            raise SetupError(msg)
    return wanted


def read_piece(folder: Path, name: str, claude_dir: Path) -> Piece:
    """Read one piece, with the Claude folder filled in."""
    root = folder / name
    if not NAME.fullmatch(name) or not root.is_dir():
        known = ", ".join(sorted(p.name for p in folder.iterdir()))
        msg = f"There's no piece called {name}. There are: {known}."
        raise SetupError(msg)
    rule, about = root / "rule.md", root / "piece.toml"
    systems = tomllib.loads(about.read_text(encoding="utf-8"))["systems"] if about.exists() else ()
    return Piece(
        name=name,
        rule=rule.read_bytes() if rule.exists() else None,
        settings=cast("Json", _fill(read_json(root / "settings.json"), _short(claude_dir))),
        systems=tuple(systems),
    )


def _short(path: Path) -> str:
    """Write a path with `~`, so that it also fits another account."""
    home = Path.home()
    return f"~/{path.relative_to(home).as_posix()}" if path.is_relative_to(home) else path.as_posix()


def _fill(value: object, claude_dir: str) -> object:
    if isinstance(value, str):
        return value.replace("{claude}", claude_dir)
    if isinstance(value, dict):
        return {k: _fill(v, claude_dir) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, claude_dir) for v in value]
    return value
