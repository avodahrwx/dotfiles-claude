"""Runs `claude` and `npx`."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from setup_claude.files import SetupError


class Programs(Protocol):
    """Something that runs a command and returns its output."""

    def find(self, name: str) -> str:
        """Return the program's path, or raise SetupError."""
        ...

    def __call__(self, argv: list[str]) -> str:
        """Run a command, or raise SetupError if it fails."""
        ...


class RealPrograms:
    """The programs on this computer, pointed at one Claude folder."""

    def __init__(self, claude_dir: Path) -> None:
        """Remember which Claude folder to use."""
        self.env = dict(os.environ)
        # Naming the usual folder would move files that Claude Code keeps next to it.
        if claude_dir == Path.home() / ".claude":
            self.env.pop("CLAUDE_CONFIG_DIR", None)
        else:
            self.env["CLAUDE_CONFIG_DIR"] = str(claude_dir)

    def find(self, name: str) -> str:
        """Return the program's path, or raise SetupError."""
        path = shutil.which(name)
        if path is None:
            msg = f"The list needs {name}, which isn't installed or isn't on PATH."
            raise SetupError(msg)
        return path

    def __call__(self, argv: list[str]) -> str:
        """Run a command, or raise SetupError if it fails."""
        done = subprocess.run(  # noqa: S603 - a found program, without a shell
            [self.find(argv[0]), *argv[1:]],
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if done.returncode:
            why = (done.stderr.strip() or done.stdout.strip())[-600:]
            msg = f"`{' '.join(argv)}` failed:\n{why}"
            raise SetupError(msg)
        return done.stdout
