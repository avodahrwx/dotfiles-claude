"""Tests for the pieces themselves."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from setup_claude.setup import Setup
from setup_claude.wanted import read_piece
from tests.fakes import FakePrograms

PIECES = Path(__file__).resolve().parent.parent / "pieces"
NAMES = [
    "autohotkey",
    "decisions-in-specs",
    "display",
    "powershell-on-windows",
    "project-checks",
    "protect-keys",
    "shared-memory",
    "skill-listing",
    "skill-use",
    "wsl",
]
# These depend on the person, the model or how much they trust Claude.
PERSONAL = {
    "model",
    "effortLevel",
    "autoMode",
    "defaultMode",
    "skipDangerousModePermissionPrompt",
    "remoteControlAtStartup",
}


def test_the_pieces_are_the_ones_in_the_design() -> None:
    assert sorted(p.name for p in PIECES.iterdir()) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_a_piece_can_be_added_and_removed(tmp_path: Path, name: str) -> None:
    claude = tmp_path / "claude"
    piece = read_piece(PIECES, name, claude)
    assert piece.rule is not None or piece.settings
    (tmp_path / "list.toml").write_text(f'pieces = ["{name}"]\n')
    setup = Setup(claude, PIECES, FakePrograms(claude), system="windows")
    plan = setup.plan(tmp_path / "list.toml")
    assert plan.steps
    plan.apply()
    setup.remove(name).apply()
    assert [p.name for p in claude.iterdir() if p.name not in {"dotfiles-claude", "settings.json"}] == []
    if piece.settings:
        assert json.loads((claude / "settings.json").read_text()) == {}


@pytest.mark.parametrize("name", NAMES)
def test_no_piece_sets_something_personal(name: str) -> None:
    text = json.dumps(read_piece(PIECES, name, Path("x")).settings)
    assert [key for key in PERSONAL if f'"{key}"' in text] == []
