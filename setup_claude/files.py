"""Reads and writes files without leaving half of one behind."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from setup_claude.merge import Json


class SetupError(Exception):
    """Something the user has to fix. The message says what."""


def write(path: Path, data: bytes) -> None:
    """Replace a file in one step. A link keeps pointing at the file that changes."""
    real = Path(os.path.realpath(path))
    real.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=real.parent, prefix=f".{real.name}.")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        if real.exists():
            shutil.copymode(real, name)
        Path(name).replace(real)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def read_json(path: Path) -> Json:
    """Read a JSON object. A missing file is an empty one."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (ValueError, OSError) as e:
        msg = f"{path} can't be read, so nothing was changed: {e}"
        raise SetupError(msg) from e
    if not isinstance(data, dict):
        msg = f"{path} doesn't hold a JSON object, so nothing was changed."
        raise SetupError(msg)
    return cast("Json", data)


def to_bytes(data: object) -> bytes:
    """Return JSON as Claude Code writes it."""
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def digest(data: bytes) -> str:
    """Return a short name for exactly this content."""
    return hashlib.sha256(data).hexdigest()
