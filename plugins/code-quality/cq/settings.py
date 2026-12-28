"""Paths and limits, in one object that tests can replace."""

from __future__ import annotations

import math
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from collections.abc import Iterator

PLUGIN_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Where things are and how long they may take."""

    home: Path
    config_dir: Path
    state_dir: Path
    claude_dir: Path
    trusted_roots: tuple[Path, ...]  # projects here may run their own code
    qml_import_paths: tuple[Path, ...]
    skip_roots: tuple[Path, ...]
    tool_dirs: tuple[Path, ...]
    dotnet_dir: Path  # build output, kept out of the projects
    roslynator_dir: Path  # rule files from install_roslynator_rules.py
    edit_timeout: float = 20
    stop_timeout: float = 120
    deadline: float = math.inf  # when the current event must be done, on the monotonic clock

    def time_left(self) -> float:
        """Return the seconds a tool may still take."""
        return min(self.deadline - time.monotonic(), self.stop_timeout)

    @classmethod
    def from_environment(cls) -> Self:
        """Return the settings for this computer, with the plugin's options."""
        home = Path.home()
        claude = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")).resolve()
        # Claude Code sets this for hooks, to this same folder. A script that people run has to work it out.
        data = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or claude / "plugins" / "data" / "code-quality-avodahrwx")
        return cls(
            home=home,
            config_dir=PLUGIN_DIR / "config",
            state_dir=data,
            claude_dir=claude,
            trusted_roots=_folders("TRUSTED_FOLDERS"),
            qml_import_paths=_folders("QML_IMPORT_PATHS"),
            skip_roots=(Path(tempfile.gettempdir()).resolve(), claude),
            tool_dirs=tuple(_tool_dirs(home)),
            dotnet_dir=data / "dotnet",
            roslynator_dir=data / "roslynator",
        )


def _folders(option: str) -> tuple[Path, ...]:
    """Return an option's folders, which are separated as in PATH. Relative ones don't count."""
    names = os.environ.get(f"CLAUDE_PLUGIN_OPTION_{option}", "").split(os.pathsep)
    folders = (Path(name.strip()).expanduser() for name in names if name.strip())
    return tuple(f for f in folders if f.is_absolute())


def _tool_dirs(home: Path) -> Iterator[Path]:
    """Yield where programs are usually installed. A session started before an install has an old PATH."""

    def root(variable: str, default: Path) -> Path:
        return Path(os.environ.get(variable) or default)

    yield home / ".local" / "bin"
    yield home / ".dotnet" / "tools"
    yield root("CARGO_HOME", home / ".cargo") / "bin"
    yield root("BUN_INSTALL", home / ".bun") / "bin"
    if os.name == "nt":
        local = root("LOCALAPPDATA", home / "AppData" / "Local")
        scoop = root("SCOOP", home / "scoop")
        yield scoop / "shims"
        yield scoop / "apps" / "llvm" / "current" / "bin"
        programs = root("PROGRAMFILES", Path("C:/Program Files"))
        yield programs / "LLVM" / "bin"
        yield programs / "dotnet"
        yield programs / "nodejs"
        yield programs / "PowerShell" / "7"
        yield root("FNM_DIR", home / "AppData" / "Roaming" / "fnm") / "aliases" / "default"
        yield local / "Biome" / "bin"
        yield local / "Microsoft" / "WinGet" / "Links"
        yield local / "Microsoft" / "WindowsApps"
    else:
        yield root("FNM_DIR", home / ".local" / "share" / "fnm") / "aliases" / "default" / "bin"
        yield Path("/opt/homebrew/bin")
        yield Path("/opt/homebrew/opt/llvm/bin")
        yield Path("/usr/local/bin")
        yield Path("/usr/local/share/dotnet")
        yield Path("/usr/bin")
