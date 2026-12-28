"""The record of what was added, so that exactly that can be removed."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path  # noqa: TC003 - dataclass field
from typing import TYPE_CHECKING, Self, cast

from setup_claude import files
from setup_claude.merge import Change

if TYPE_CHECKING:
    from collections.abc import Sequence

    from setup_claude.merge import Json


@dataclass
class SettingsRecord:
    """What a piece wants in the settings, and what was really added for it."""

    wanted: Json
    changes: list[Change]


@dataclass
class State:
    """Everything the script added to one Claude folder."""

    file: Path
    rules: dict[str, list[str]] = field(default_factory=dict)  # each version that may be on disk
    settings: dict[str, SettingsRecord] = field(default_factory=dict)
    marketplaces: list[str] = field(default_factory=list)
    plugins: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, claude_dir: Path) -> Self:
        """Read the record, or start an empty one."""
        file = claude_dir / "dotfiles-claude" / "state.json"
        data = files.read_json(file)
        try:
            return cls._from_json(file, data)
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            msg = f"{file} is damaged, so nothing was changed. Restore it from a backup, or delete it to start over."
            raise files.SetupError(msg) from e

    @classmethod
    def _from_json(cls, file: Path, data: Json) -> Self:
        settings = cast("dict[str, dict[str, object]]", data.get("settings", {}))
        return cls(
            file=file,
            rules=cast("dict[str, list[str]]", data.get("rules", {})),
            settings={
                name: SettingsRecord(
                    wanted=cast("Json", r["wanted"]),
                    changes=[Change.from_json(c) for c in cast("Sequence[Json]", r["changes"])],
                )
                for name, r in settings.items()
            },
            marketplaces=cast("list[str]", data.get("marketplaces", [])),
            plugins=cast("list[str]", data.get("plugins", [])),
            skills=cast("list[str]", data.get("skills", [])),
        )

    def save(self) -> None:
        """Write the record, or delete it if nothing is left in it."""
        data = asdict(self)
        del data["file"]
        if any(data.values()):
            files.write(self.file, files.to_bytes(data))
        else:
            self.file.unlink(missing_ok=True)
