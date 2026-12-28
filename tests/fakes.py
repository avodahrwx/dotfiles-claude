"""A stand-in for the `claude` and `npx` programs that remembers what it was told."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class FakeError(Exception):
    """What the fake raises for a command that should fail."""


@dataclass
class FakePrograms:
    """Behaves like the plugin commands, as far as the setup script uses them."""

    claude_dir: Path
    marketplaces: set[str] = field(default_factory=set)
    plugins: set[str] = field(default_factory=set)
    calls: list[str] = field(default_factory=list)
    fail_on: str = ""
    dependencies: dict[str, str] = field(default_factory=dict)  # of a bundle
    manifests: dict[str, dict[str, object]] = field(default_factory=dict)

    def find(self, name: str) -> str:
        """Pretend that every program is installed."""
        return name

    def __call__(self, argv: list[str]) -> str:
        """Run one command."""
        line = " ".join(argv)
        if self.fail_on and self.fail_on in line:
            raise FakeError(line)
        match argv:
            case ["claude", "plugin", "list", "--json"]:
                return json.dumps([self._entry(p) for p in sorted(self.plugins)])
            case ["claude", "plugin", "marketplace", "list", "--json"]:
                return json.dumps([{"name": m} for m in sorted(self.marketplaces)])
            case _:
                pass
        self.calls.append(line)
        match argv:
            case ["claude", "plugin", "marketplace", "add", source]:
                self.marketplaces.add(source.split("/")[0])
            case ["claude", "plugin", "marketplace", "remove", name]:
                self.marketplaces.discard(name)
            case ["claude", "plugin", "install", plugin]:
                self.plugins |= {plugin, self.dependencies.get(plugin, plugin)}
            case ["claude", "plugin", "uninstall", plugin, "--prune", "-y"]:
                self.plugins -= {plugin, self.dependencies.get(plugin, plugin)}
            case ["npx", "-y", "skills", "add", _, "-g", "-a", "claude-code", "-s", name, "-y"]:
                (self.claude_dir / "skills" / name).mkdir(parents=True)
            case ["npx", "-y", "skills", "remove", name, "-g", "-a", "claude-code", "-y"]:
                (self.claude_dir / "skills" / name).rmdir()
            case _:
                raise AssertionError(line)
        return ""

    def _entry(self, plugin: str) -> dict[str, object]:
        folder = self.claude_dir / "plugins" / "cache" / plugin.replace("@", "-")
        manifest = folder / ".claude-plugin" / "plugin.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(self.manifests.get(plugin, {})), encoding="utf-8")
        return {"id": plugin, "installPath": str(folder)}
