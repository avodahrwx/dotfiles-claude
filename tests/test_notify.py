"""Tests for the notify plugin's shell script."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "notify"
ESC, BEL = "\x1b", "\x07"


def shell() -> str:
    """Return the shell that Claude Code uses for hooks: `sh`, or Git Bash on Windows."""
    if os.name != "nt":
        return "/bin/sh"
    git = shutil.which("git")
    assert git is not None
    return next(str(p / "bin/bash.exe") for p in Path(git).resolve().parents if (p / "bin/bash.exe").exists())


def sequence(kind: str, cwd: Path, **terminal: str) -> str:
    env = {
        k: v for k, v in os.environ.items() if k not in {"OS", "TERM_PROGRAM", "KITTY_WINDOW_ID", "TERM", "WT_SESSION"}
    }
    script = (PLUGIN / "notify.sh").as_posix()
    done = subprocess.run(  # noqa: S603 - our own script
        [shell(), script, kind], cwd=cwd, env=env | terminal, capture_output=True, check=True, stdin=subprocess.DEVNULL
    )
    answer = json.loads(done.stdout)
    assert list(answer) == ["terminalSequence"]
    text = answer["terminalSequence"]
    assert isinstance(text, str)
    return text


@pytest.mark.parametrize(("kind", "says"), [("permission", "approval"), ("idle", "waiting"), ("done", "finished")])
def test_each_event_has_its_own_message(tmp_path: Path, kind: str, says: str) -> None:
    text = sequence(kind, tmp_path, TERM_PROGRAM="iTerm.app")
    assert text.startswith(f"{ESC}]9;")
    assert text.endswith(BEL)
    assert says in text


@pytest.mark.parametrize(
    ("terminal", "start"),
    [
        ({"KITTY_WINDOW_ID": "1"}, f"{ESC}]99;"),
        ({"TERM_PROGRAM": "ghostty"}, f"{ESC}]777;notify;"),
        ({"TERM_PROGRAM": "WarpTerminal"}, f"{ESC}]777;notify;"),
        ({"TERM_PROGRAM": "iTerm.app"}, f"{ESC}]9;"),
        ({"TERM_PROGRAM": "WezTerm"}, f"{ESC}]9;"),
    ],
)
def test_the_sequence_fits_the_terminal(tmp_path: Path, terminal: dict[str, str], start: str) -> None:
    assert sequence("done", tmp_path, **terminal).startswith(start)


@pytest.mark.parametrize("terminal", [{}, {"WT_SESSION": "x"}])
def test_a_terminal_without_notifications_gets_a_bell(tmp_path: Path, terminal: dict[str, str]) -> None:
    assert sequence("done", tmp_path, **terminal) == BEL


def on_windows(tmp_path: Path, exit_code: int, **terminal: str) -> tuple[str, list[str]]:
    """Run the script as on Windows with a fake PowerShell. Return its output and what PowerShell was given."""
    programs, folder = tmp_path / "bin", tmp_path / "my proj"
    programs.mkdir()
    folder.mkdir()
    fake = programs / "powershell.exe"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >../given\nexit {exit_code}\n', encoding="utf-8", newline="\n")
    fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in {"TERM_PROGRAM", "KITTY_WINDOW_ID"}}
    env |= {"OS": "Windows_NT", "PATH": f"{programs}{os.pathsep}{env['PATH']}"} | terminal
    done = subprocess.run(  # noqa: S603 - our own script
        [shell(), (PLUGIN / "notify.sh").as_posix(), "idle"],
        cwd=folder,
        env=env,
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
        text=True,
    )
    given = tmp_path / "given"
    return done.stdout, given.read_text(encoding="utf-8").splitlines() if given.exists() else []


def test_windows_shows_its_own_notification(tmp_path: Path) -> None:
    output, given = on_windows(tmp_path, 0, WT_SESSION="x")
    assert output == ""
    assert given[-3].endswith("/toast.ps1")
    assert Path(given[-3]).name in {p.name for p in PLUGIN.iterdir()}
    assert given[-2:] == ["Claude is waiting for you", "my proj"]


def test_windows_gets_a_bell_if_its_notification_fails(tmp_path: Path) -> None:
    output, given = on_windows(tmp_path, 1)
    assert given
    assert json.loads(output) == {"terminalSequence": BEL}


def test_wezterm_shows_its_own_notification_on_windows(tmp_path: Path) -> None:
    output, given = on_windows(tmp_path, 0, TERM_PROGRAM="WezTerm")
    assert not given
    assert "waiting" in output


def test_the_folder_is_named_and_cannot_break_anything(tmp_path: Path) -> None:
    folder = tmp_path / ("my proj;é'$(x)" if os.name == "nt" else 'my proj;é"\\\x07\n$(x)')
    folder.mkdir()
    text = sequence("done", folder, TERM_PROGRAM="iTerm.app")
    assert "my proj" in text
    assert text.count(BEL) == 1
    assert text.count(";") == 1


def test_the_hooks_name_only_kinds_the_script_knows() -> None:
    hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
    commands = [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]
    assert [c.rsplit(" ", 1)[1] for c in commands] == ["permission", "idle", "done"]
