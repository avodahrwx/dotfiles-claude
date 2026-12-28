"""Finds programs safely and runs them with a time limit."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Container, Mapping, Sequence

    from cq.settings import Settings


NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
# Without a console window, Qt tools show errors and usage in a dialog, which waits for a click.
NO_DIALOGS = {"QT_COMMAND_LINE_PARSER_NO_GUI_MESSAGE_BOXES": "1"}


class ToolError(Exception):
    """A tool is missing, crashed or took too long."""

    def __init__(self, tool: str, reason: str) -> None:
        """Remember which tool failed and why."""
        super().__init__(f"{tool} {reason}")
        self.tool = tool
        self.reason = reason


@dataclass(frozen=True)
class Result:
    """What a program returned."""

    code: int
    out: str
    err: str


def find_tool(name: str, s: Settings, *, repo: Path | None) -> Path:
    """Return the program's absolute path, never one inside the repo being checked.

    `shutil.which` isn't safe here: on Windows it looks in the current folder first.
    """
    on_path = (Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p)
    inside = repo.resolve() if repo else None
    for folder in (*on_path, *s.tool_dirs):
        exe = folder / (f"{name}.exe" if os.name == "nt" else name)
        if folder.is_absolute() and _is_program(exe) and not (inside and folder.resolve().is_relative_to(inside)):
            return exe
    raise ToolError(name, "isn't installed")


def _is_program(path: Path) -> bool:
    if os.name == "nt":
        return os.path.lexists(path)  # the Microsoft Store's links can't be followed
    return path.is_file() and os.access(path, os.X_OK)


def run(  # noqa: PLR0913 - what a process needs, all by name
    argv: Sequence[str | Path],
    *,
    cwd: Path,
    timeout: float,
    stdin: str | None = None,
    ok: Container[int] = (0, 1),
    env: Mapping[str, str] | None = None,
) -> Result:
    """Run a program and return its output as text, with newlines untouched."""
    tool = Path(argv[0]).stem
    try:
        process = subprocess.Popen(  # noqa: S603 - absolute paths from find_tool, no shell
            [str(a) for a in argv],
            cwd=cwd,
            env={**os.environ, **NO_DIALOGS, **(env or {})},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=NO_WINDOW,
            start_new_session=True,  # so that it can be stopped with everything it starts
        )
    except OSError as e:
        raise ToolError(tool, f"couldn't start ({e.strerror})") from e
    try:
        out, err = process.communicate((stdin or "").encode(), timeout=max(timeout, 0.1))
    except subprocess.TimeoutExpired as e:
        _end_tree(process)
        raise ToolError(tool, f"timed out after {timeout:.0f} s") from e
    result = Result(process.returncode, out.decode(errors="replace"), err.decode(errors="replace"))
    if result.code not in ok:
        detail = next((x.strip() for x in (result.err + "\n" + result.out).splitlines() if x.strip()), "no output")
        raise ToolError(tool, f"failed with exit code {result.code} ({detail[:200]})")
    return result


def _end_tree(process: subprocess.Popen[bytes]) -> None:
    """End the program and everything it started."""
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run(  # noqa: S603 - fixed system program
            [taskkill, "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False, creationflags=NO_WINDOW
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.kill()
    process.wait()
