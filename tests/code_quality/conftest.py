"""Shared fixtures: a throwaway repo and settings that point at temp folders."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from typing import NoReturn

import pytest

from cq import checks, formatters, linters
from cq.event import Edit
from cq.settings import Settings
from cq.tools import ToolError, find_tool

type Response = dict[str, object]

ROSLYNATOR = Path(__file__).resolve().parents[2] / ".cache" / "roslynator"


def missing(tool: str) -> NoReturn:
    """Skip the test, or fail it if this computer must have the tool."""
    if tool in os.environ.get("REQUIRED_TOOLS", "").split():
        pytest.fail(f"{tool} isn't installed")
    pytest.skip(f"{tool} isn't installed")


@pytest.fixture(autouse=True)
def _skip_without_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip a test when it reaches a program that this computer doesn't have."""

    def find(name: str, s: Settings, *, repo: Path | None) -> Path:
        try:
            found = find_tool(name, s, repo=repo)
        except ToolError:
            missing(name)
        if name == "node" and formatters.find_script(found, formatters.PRETTIER_SCRIPT) is None:
            missing("prettier")
        return found

    for module in (checks, formatters, linters):
        monkeypatch.setattr(module, "find_tool", find)


def event(path: str = "a.py", **response: object) -> Response:
    """Build a PostToolUse event."""
    return {"session_id": "s1", "tool_input": {"file_path": path}, "tool_response": {"filePath": path, **response}}


def created(path: Path) -> Edit:
    """Describe a file that was just created."""
    return Edit(path=path, session="s1", is_new=True, before=None, changed=None)


def edited(path: Path, before: str, changed: frozenset[int] = frozenset({1})) -> Edit:
    """Describe an edit to a file that existed."""
    return Edit(path=path, session="s1", is_new=False, before=before, changed=changed)


def write(path: Path, text: str) -> Path:
    """Write text without newline translation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return an empty repo in a trusted folder."""
    root = tmp_path / "projects" / "demo"
    (root / ".git").mkdir(parents=True)
    return root


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Return settings that trust the temp projects folder."""
    claude = tmp_path / "claude"
    claude.mkdir()
    return replace(
        Settings.from_environment(),
        home=tmp_path,
        state_dir=tmp_path / "state",
        claude_dir=claude,
        trusted_roots=(tmp_path / "projects",),
        skip_roots=(claude,),
        dotnet_dir=tmp_path / "output" / "dotnet",
    )


@pytest.fixture
def untrusted_settings(settings: Settings) -> Settings:
    """Return the same settings with no trusted folder."""
    return replace(settings, trusted_roots=())
