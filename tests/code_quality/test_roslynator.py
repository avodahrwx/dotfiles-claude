"""Tests for the script that installs the Roslynator rules, without a download."""

from __future__ import annotations

import io
import zipfile
from hashlib import sha256
from typing import TYPE_CHECKING

import pytest

import install_roslynator_rules as rules

if TYPE_CHECKING:
    from pathlib import Path


def package() -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("analyzers/dotnet/roslyn5.0/cs/A.dll", b"new")
        z.writestr("analyzers/dotnet/roslyn4.7/cs/Old.dll", b"old")
        z.writestr("analyzers/dotnet/roslyn5.0/cs/readme.txt", b"no")
    return data.getvalue()


def test_only_the_rules_are_installed(tmp_path: Path) -> None:
    data = package()
    rules.install(data, tmp_path / "rules", sha256(data).hexdigest())
    assert {p.name: p.read_bytes() for p in (tmp_path / "rules").iterdir()} == {"A.dll": b"new"}


def test_a_wrong_download_installs_nothing(tmp_path: Path) -> None:
    with pytest.raises(rules.WrongDownloadError):
        rules.install(package(), tmp_path / "rules", "0" * 64)
    assert not (tmp_path / "rules").exists()
