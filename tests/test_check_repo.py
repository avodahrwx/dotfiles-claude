"""Tests for the repository's own checks."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from tools.check_repo import differing_copies, missing_bumps, personal_paths, unlisted

if TYPE_CHECKING:
    from pathlib import Path


def put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603, S607


def plugin(root: Path, name: str, version: str) -> None:
    put(root / "plugins" / name / ".claude-plugin" / "plugin.json", json.dumps({"name": name, "version": version}))


# The name is filled in later, so that this file passes its own check.
@pytest.mark.parametrize("path", [r"C:\Users\{}\x", "C:/Users/{}/x", r"C:\\Users\\{}", "/home/{}/x", "/Users/{}/x"])
def test_a_personal_path_is_reported(tmp_path: Path, path: str) -> None:
    file = put(tmp_path / "a.md", f"first\nsee {path.format('jdoe')}\n")
    (problem,) = personal_paths([file])
    assert "a.md:2" in problem


@pytest.mark.parametrize(
    "text", ["~/x", "/home/runner/x", "https://example.com/users/x", "$HOME/x", "C:/Users/someone/x"]
)
def test_a_general_path_is_allowed(tmp_path: Path, text: str) -> None:
    assert personal_paths([put(tmp_path / "a.md", text)]) == []


def test_a_binary_file_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(b"\x89PNG\xff\x00")
    assert personal_paths([tmp_path / "a.png"]) == []


@pytest.fixture
def base(tmp_path: Path) -> str:
    """Return the tree of a repo with one plugin. A tree needs no commit, so nothing is signed."""
    git(tmp_path, "init", "-q")
    plugin(tmp_path, "one", "1.0.0")
    put(tmp_path / "plugins/one/hook.py", "a = 1\n")
    put(tmp_path / "CHANGELOG.md", "- one 1.0.0: first\n")
    git(tmp_path, "add", "-A")
    return git(tmp_path, "write-tree")


def test_an_unchanged_plugin_needs_no_new_version(tmp_path: Path, base: str) -> None:
    assert missing_bumps(tmp_path, base) == []


def test_a_changed_plugin_needs_a_new_version(tmp_path: Path, base: str) -> None:
    put(tmp_path / "plugins/one/hook.py", "a = 2\n")
    (problem,) = missing_bumps(tmp_path, base)
    assert "one" in problem
    assert "version" in problem


def test_a_new_version_needs_a_changelog_line(tmp_path: Path, base: str) -> None:
    plugin(tmp_path, "one", "1.0.1")
    (problem,) = missing_bumps(tmp_path, base)
    assert "CHANGELOG.md" in problem
    put(tmp_path / "CHANGELOG.md", "- one 1.0.1: second\n- one 1.0.0: first\n")
    assert missing_bumps(tmp_path, base) == []


def test_a_new_plugin_needs_a_changelog_line(tmp_path: Path, base: str) -> None:
    plugin(tmp_path, "two", "1.0.0")
    git(tmp_path, "add", "-A")
    (problem,) = missing_bumps(tmp_path, base)
    assert "two 1.0.0" in problem


def test_a_deleted_plugin_needs_nothing(tmp_path: Path, base: str) -> None:
    (tmp_path / "plugins/one/hook.py").unlink()
    (tmp_path / "plugins/one/.claude-plugin/plugin.json").unlink()
    assert missing_bumps(tmp_path, base) == []


def test_unlisted_plugins_and_pieces_are_reported(tmp_path: Path) -> None:
    plugin(tmp_path, "one", "1.0.0")
    plugin(tmp_path, "two", "1.0.0")
    put(tmp_path / "pieces/wsl/rule.md", "x")
    put(tmp_path / "pieces/display/settings.json", "{}")
    put(
        tmp_path / ".claude-plugin/marketplace.json",
        json.dumps({"plugins": [{"name": "one", "source": "./plugins/one"}]}),
    )
    put(tmp_path / "README.md", "| `one` | x |\n| `two` | x |\n| `wsl` | x |\n")
    problems = unlisted(tmp_path)
    assert [p.split(":")[0] for p in problems] == ["plugins/two", "pieces/display"]


def test_shared_files_must_be_the_same(tmp_path: Path) -> None:
    for name in ("command-guard", "window-guard"):
        put(tmp_path / "plugins" / name / "hooks/shell.ts", "a\n")
    assert differing_copies(tmp_path) == []
    put(tmp_path / "plugins/window-guard/hooks/shell.ts", "b\n")
    assert "shell.ts" in differing_copies(tmp_path)[0]
