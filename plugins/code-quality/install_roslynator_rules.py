"""Installs the Roslynator rules that the plugin passes to `dotnet build`. Run it once, by hand.

Usage: install_roslynator_rules.py [folder]
"""

from __future__ import annotations

import io
import sys
import urllib.request
import zipfile
from hashlib import sha256
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cq.settings import Settings

VERSION = "5.1.1"
SHA256 = "ef2e556a394da1dde36470323407088174ec520dd328b1de9acdc115f035a2dc"
URL = f"https://api.nuget.org/v3-flatcontainer/roslynator.analyzers/{VERSION}/roslynator.analyzers.{VERSION}.nupkg"
RULES = PurePosixPath("analyzers/dotnet/roslyn5.0/cs")


class WrongDownloadError(Exception):
    """The download isn't the file this script was written for."""


def install(package: bytes, target: Path, expected: str) -> None:
    """Check the package and copy its rule files to the target folder."""
    if sha256(package).hexdigest() != expected:
        message = "The download doesn't match the expected hash, so nothing was installed."
        raise WrongDownloadError(message)
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        names = [n for n in map(PurePosixPath, z.namelist()) if n.parent == RULES and n.suffix == ".dll"]
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            (target / name.name).write_bytes(z.read(str(name)))


def main() -> None:
    """Download the rules and install them."""
    target = Path(sys.argv[1]) if sys.argv[1:] else Settings.from_environment().roslynator_dir
    with urllib.request.urlopen(URL, timeout=60) as answer:
        install(answer.read(), target, SHA256)
    print(f"Installed the Roslynator {VERSION} rules in {target}")  # noqa: T201


if __name__ == "__main__":
    main()
