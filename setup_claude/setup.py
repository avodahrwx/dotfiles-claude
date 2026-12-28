"""Works out what has to change, and changes it."""

from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, cast

from setup_claude import files
from setup_claude.files import SetupError, digest
from setup_claude.merge import add, remove
from setup_claude.programs import Programs, RealPrograms
from setup_claude.state import SettingsRecord, State
from setup_claude.wanted import Wanted, read_list, read_piece

if TYPE_CHECKING:
    from collections.abc import Callable

    from setup_claude.merge import Change, Json

__all__ = ["Plan", "Setup", "SetupError", "Step"]

SYSTEM = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
# Settings that don't come from a piece. The colon can't be in a piece's name.
OPTIONS, AUTO_UPDATE = ":options", ":auto-update"
OLDEST_PYTHON = (3, 12)
KEEP_BACKUPS = 10
PLUGIN = ("claude", "plugin")
MARKETPLACE = (*PLUGIN, "marketplace")


@dataclass(frozen=True)
class Step:
    """One thing to do. Without a text it's only bookkeeping."""

    text: str
    run: Callable[[], None]


@dataclass
class Plan:
    """What to do, and what the user should know."""

    steps: list[Step] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def apply(self) -> None:
        """Do every step."""
        for step in self.steps:
            step.run()


@dataclass
class Merged:
    """New settings with their record."""

    settings: Json
    record: dict[str, SettingsRecord]
    notes: list[str]


class Setup:
    """One Claude folder, and the pieces that can go into it."""

    def __init__(
        self,
        claude_dir: Path,
        pieces_dir: Path,
        programs: Programs | None = None,
        *,
        replace: frozenset[str] = frozenset(),
        system: str = SYSTEM,
    ) -> None:
        """Load the record of what was added before."""
        self.claude_dir = claude_dir
        self.pieces_dir = pieces_dir
        self.programs = programs or RealPrograms(claude_dir)
        self.replace = replace
        self.system = system
        self.settings_file = claude_dir / "settings.json"
        self.state = State.load(claude_dir)

    # Planning

    def plan(self, list_file: Path) -> Plan:
        """Compare the list with this computer."""
        wanted = read_list(list_file)
        plan = Plan()
        rules: dict[str, bytes] = {}
        settings: dict[str, Json] = {}
        for name in wanted.pieces:
            piece = read_piece(self.pieces_dir, name, self.claude_dir)
            if piece.systems and self.system not in piece.systems:
                plan.notes.append(f"{name} is only for {' and '.join(piece.systems)}, so it was skipped.")
                continue
            if piece.rule is not None:
                rules[name] = piece.rule
            if piece.settings:
                settings[name] = piece.settings
        files.read_json(self.settings_file)  # stop here if it's broken
        self._plan_rules(plan, rules)
        self._plan_plugins(plan, wanted)
        self._plan_skills(plan, wanted.skills)
        self._plan_settings(plan, lambda now, arriving: settings | self._plugin_settings(wanted, now, arriving, plan))
        return plan

    def remove(self, piece: str) -> Plan:
        """Take out one piece and leave the others as they are."""
        if piece.startswith(":") or (piece not in self.state.rules and piece not in self.state.settings):
            msg = f"{piece} wasn't installed by this script. For a plugin, use `claude plugin uninstall`."
            raise SetupError(msg)
        plan = Plan()
        if piece in self.state.rules:
            self._drop_rule(plan, piece)
        left = {name: r.wanted for name, r in self.state.settings.items() if name != piece}
        self._plan_settings(plan, lambda _now, _arriving: left)
        return plan

    def _plan_rules(self, plan: Plan, wanted: dict[str, bytes]) -> None:
        for name, content in wanted.items():
            file = self._rule_file(name)
            ours = self.state.rules.get(name, [])
            current = digest(file.read_bytes()) if file.exists() else None
            if current == digest(content) and ours:
                continue
            if current is not None and current not in ours:
                why = "was edited" if ours else "was already there"
                plan.notes.append(f"{file.name} {why}, so it was left alone.")
                continue
            text = f"{'Add' if current is None else 'Update'} the rule {name}"
            plan.steps.append(Step(text, partial(self._write_rule, name, content)))
        for name in [n for n in self.state.rules if n not in wanted]:
            self._drop_rule(plan, name)

    def _drop_rule(self, plan: Plan, name: str) -> None:
        file = self._rule_file(name)
        if file.exists() and digest(file.read_bytes()) not in self.state.rules[name]:
            plan.notes.append(f"{file.name} was edited, so it was left in place.")
            plan.steps.append(Step("", partial(self._forget_rule, name)))
        else:
            plan.steps.append(Step(f"Remove the rule {name}", partial(self._delete_rule, name)))

    def _plan_plugins(self, plan: Plan, wanted: Wanted) -> None:
        state = self.state
        if not (wanted.plugins or wanted.marketplaces or state.plugins or state.marketplaces):
            return
        markets = {cast("str", m["name"]) for m in self._ask("claude", "plugin", "marketplace", "list", "--json")}
        plugins = {cast("str", p["id"]) for p in self._ask("claude", "plugin", "list", "--json")}
        for plugin in wanted.plugins:
            market = plugin.split("@")[1]
            if market not in markets and market not in wanted.marketplaces:
                msg = f"{plugin}: add {market} to [marketplaces] in the list."
                raise SetupError(msg)
        for name, source in wanted.marketplaces.items():
            if name not in markets:
                run = partial(self._install, state.marketplaces, name, [*MARKETPLACE, "add", source])
                plan.steps.append(Step(f"Add the marketplace {name} ({source})", run))
        for plugin in dict.fromkeys(wanted.plugins):
            if plugin not in plugins:
                run = partial(self._install, state.plugins, plugin, [*PLUGIN, "install", plugin])
                plan.steps.append(Step(f"Install the plugin {plugin}", run))
        self._plan_goodbyes(plan, wanted, markets, plugins)
        if any(p not in wanted.plugins for p in state.plugins):
            plan.steps.append(Step("", partial(self._install_again, plan, wanted.plugins)))

    def _plan_goodbyes(self, plan: Plan, wanted: Wanted, markets: set[str], plugins: set[str]) -> None:
        """Uninstall what the list no longer names."""
        state = self.state
        gone = [p for p in state.plugins if p not in wanted.plugins]
        for plugin in gone:
            argv = [*PLUGIN, "uninstall", plugin, "--prune", "-y"] if plugin in plugins else None
            text = f"Uninstall the plugin {plugin}" if argv is not None else ""
            plan.steps.append(Step(text, partial(self._uninstall, state.plugins, plugin, argv)))
        for name in [m for m in state.marketplaces if m not in wanted.marketplaces]:
            if not gone and _uses(name, plugins):
                plan.notes.append(_kept(name))
            else:
                text = f"Remove the marketplace {name}" if name in markets else ""
                plan.steps.append(Step(text, partial(self._remove_marketplace, plan, name)))

    def _plan_skills(self, plan: Plan, wanted: dict[str, str]) -> None:
        skills = self.claude_dir / "skills"
        npx = ["npx", "-y", "skills"]
        for name, source in wanted.items():
            if not (skills / name).exists():
                self.programs.find("npx")
                argv = [*npx, "add", source, "-g", "-a", "claude-code", "-s", name, "-y"]
                run = partial(self._install, self.state.skills, name, argv)
                plan.steps.append(Step(f"Add the skill {name} ({source})", run))
        for name in [s for s in self.state.skills if s not in wanted]:
            argv = [*npx, "remove", name, "-g", "-a", "claude-code", "-y"] if (skills / name).exists() else None
            text = f"Remove the skill {name}" if argv is not None else ""
            plan.steps.append(Step(text, partial(self._uninstall, self.state.skills, name, argv)))

    def _plan_settings(self, plan: Plan, wanted: Callable[[Json, bool], dict[str, Json]]) -> None:
        now = files.read_json(self.settings_file)
        merged = self._merge(now, wanted(now, True))  # noqa: FBT003 - named in the type of `wanted`
        plan.notes += merged.notes
        before, after = _names(self.state.settings), _names(merged.record)
        added = [n for n in after if n not in before]
        removed = [n for n in before if n not in after]
        text = "; ".join(
            f"{verb} {', '.join(dict.fromkeys(names))}"
            for verb, names in (("Remove from the settings:", removed), ("Add to the settings:", added))
            if names
        )
        # Installing a plugin can make new settings necessary, so look again after the other steps.
        if text or plan.steps or _order_free(now) != _order_free(merged.settings):
            plan.steps.append(Step(text, lambda: self._write_settings(wanted)))

    def _plugin_settings(self, wanted: Wanted, now: Json, arriving: bool, plan: Plan) -> dict[str, Json]:  # noqa: FBT001
        """Return the settings for marketplaces and plugins. `arriving` counts what's still to be installed."""
        known = cast("Json", now.get("extraKnownMarketplaces", {}))
        update: Json = {}
        for name in wanted.auto_update:
            if name in known or (arriving and name in wanted.marketplaces and name not in self._markets()):
                update[name] = {"autoUpdate": True}
            elif arriving:
                plan.notes.append(f"Turn on updates for the marketplace {name} yourself, in /plugin.")
        options = {plugin: dict(values) for plugin, values in wanted.options.items()}
        configs = cast("dict[str, dict[str, Json]]", now.get("pluginConfigs", {}))
        for plugin in self._plugins_with_python() if wanted.plugins else ():
            current = configs.get(plugin, {}).get("options", {}).get("python")
            ours = self._recorded_python(plugin)
            if "python" in options.get(plugin, {}) or (current is not None and current != ours):
                continue
            keep = isinstance(ours, str) and Path(ours).exists()
            options.setdefault(plugin, {})["python"] = ours if keep else _python()
        result: dict[str, Json] = {}
        if options:
            result[OPTIONS] = {"pluginConfigs": {p: {"options": o} for p, o in options.items()}}
        if update:
            result[AUTO_UPDATE] = {"extraKnownMarketplaces": update}
        return result

    def _merge(self, settings: Json, wanted: dict[str, Json]) -> Merged:
        """Take out everything that was added before, then add what's wanted now."""
        new = settings
        kept: dict[str, list[Change]] = {}
        replace = set(self.replace)
        for name in reversed(list(self.state.settings)):
            changes = self.state.settings[name].changes
            values = {".".join(c.path): c for c in changes if c.kind == "value"}
            before = new
            new, edited = remove(new, changes)
            kept[name] = [c for n, c in values.items() if n in edited]
            replace |= {n for n, c in values.items() if c.replaced and n not in edited and _is_set(before, c)}
        notes: list[str] = []
        record: dict[str, SettingsRecord] = {}
        for name, values in wanted.items():
            new, added, conflicts = add(new, values, replace=frozenset(replace))
            mine = kept.pop(name, [])
            edited = [".".join(c.path) for c in mine]
            notes += [
                f"{c} {'was edited' if c in edited else 'already has another value'}, so it was left alone."
                for c in conflicts
            ]
            record[name] = SettingsRecord(values, added + [c for c in mine if ".".join(c.path) in conflicts])
        notes += [f"{'.'.join(c.path)} was edited, so it was left in place." for cs in kept.values() for c in cs]
        return Merged(new, record, notes)

    # Doing

    def _write_rule(self, name: str, content: bytes) -> None:
        self.state.rules[name] = [*self.state.rules.get(name, []), digest(content)][-2:]
        self.state.save()
        files.write(self._rule_file(name), content)

    def _delete_rule(self, name: str) -> None:
        file = self._rule_file(name)
        file.unlink(missing_ok=True)
        if not (file.parent.is_symlink() or file.parent.is_junction()):
            with contextlib.suppress(OSError):  # it holds other rules
                file.parent.rmdir()
        self._forget_rule(name)

    def _forget_rule(self, name: str) -> None:
        del self.state.rules[name]
        self.state.save()

    def _install(self, record: list[str], name: str, argv: list[str]) -> None:
        """Record it first: a crash must not leave something behind that nobody knows about."""
        if name not in record:
            record.append(name)
        self.state.save()
        try:
            self.programs(argv)
        except Exception:
            record.remove(name)
            self.state.save()
            raise

    def _uninstall(self, record: list[str], name: str, argv: list[str] | None) -> None:
        if argv is not None:
            self.programs(argv)
        record.remove(name)
        self.state.save()

    def _install_again(self, plan: Plan, wanted: list[str]) -> None:
        """Bring back what went along with a bundle although the list names it."""
        left = {str(p["id"]) for p in self._ask("claude", "plugin", "list", "--json")}
        for plugin in wanted:
            if plugin not in left:
                self._install(self.state.plugins, plugin, [*PLUGIN, "install", plugin])
                plan.notes.append(f"{plugin} went along with a bundle, so it was installed again.")

    def _remove_marketplace(self, plan: Plan, name: str) -> None:
        """Look again first: only now is it clear which plugins went along with a bundle."""
        if _uses(name, {str(p["id"]) for p in self._ask("claude", "plugin", "list", "--json")}):
            plan.notes.append(_kept(name))
            return
        argv = [*MARKETPLACE, "remove", name] if name in self._markets() else None
        self._uninstall(self.state.marketplaces, name, argv)

    def _write_settings(self, wanted: Callable[[Json, bool], dict[str, Json]]) -> None:
        now = files.read_json(self.settings_file)
        merged = self._merge(now, wanted(now, False))  # noqa: FBT003 - named in the type of `wanted`
        old = self.state.settings
        if _order_free(now) != _order_free(merged.settings):
            # Until the file is written, the record covers what's in it now and what's about to be.
            self._record_settings(_both(old, merged.record))
            try:
                if self.settings_file.exists():
                    self._back_up()
                files.write(self.settings_file, files.to_bytes(merged.settings))
            except Exception:
                self._record_settings(old)
                raise
        self._record_settings(merged.record)

    def _record_settings(self, record: dict[str, SettingsRecord]) -> None:
        if _comparable(record) != _comparable(self.state.settings):
            self.state.settings = record
            self.state.save()

    def _back_up(self) -> None:
        folder = self.claude_dir / "dotfiles-claude" / "backups"
        name = f"settings-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10**9:09}.json"
        files.write(folder / name, self.settings_file.read_bytes())
        for old in sorted(folder.iterdir())[:-KEEP_BACKUPS]:
            old.unlink()

    # Looking

    def status(self) -> list[str]:
        """Describe what's installed, what was edited and what's missing."""
        state = self.state
        pieces = sorted({*state.rules, *(n for n in state.settings if not n.startswith(":"))})
        lines = [
            f"Pieces: {', '.join(pieces) or 'none'}",
            f"Plugins: {', '.join(state.plugins) or 'none'}",
            f"Skills: {', '.join(state.skills) or 'none'}",
        ]
        for name, ours in state.rules.items():
            file = self._rule_file(name)
            if not file.exists():
                lines.append(f"{file.name} is missing.")
            elif digest(file.read_bytes()) not in ours:
                lines.append(f"{file.name} was edited.")
        now = files.read_json(self.settings_file)
        lines += self._merge(now, {n: r.wanted for n, r in state.settings.items()}).notes
        lines += self.python_problems()
        lines += self._stray_notes(now)
        return lines

    def python_problems(self) -> list[str]:
        """Name the plugins whose Python doesn't work here. The setting may come from another computer."""
        if not self.state.plugins:
            return []
        now = files.read_json(self.settings_file)
        configs = cast("dict[str, dict[str, Json]]", now.get("pluginConfigs", {}))
        problems = []
        for plugin in self._plugins_with_python():
            python = str(configs.get(plugin, {}).get("options", {}).get("python", "python3"))
            try:
                done = subprocess.run(  # noqa: S603 - the program the plugin would start
                    [python, "-c", "import sys; print(*sys.version_info[:2])"],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=True,
                )
                version = tuple(int(x) for x in done.stdout.split())
            except subprocess.TimeoutExpired:
                problems.append(f"{plugin}: Python as {python} gave no answer in 20 seconds, so it wasn't checked.")
                continue
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                problems.append(f"{plugin} can't start Python as {python} ({e}).")
                continue
            if version < OLDEST_PYTHON:
                problems.append(f"{plugin} needs Python 3.12 or later, and {python} is older.")
        return problems

    def _stray_notes(self, now: Json) -> list[str]:
        """Count the notes that sessions wrote before the shared memory folder was set."""
        if "shared-memory" not in self.state.settings:
            return []
        shared = Path(str(now.get("autoMemoryDirectory", ""))).expanduser().resolve()
        found = [
            f
            for f in (self.claude_dir / "projects").glob("*/memory/*.md")
            if f.parent.resolve() != shared and f.name != "MEMORY.md"
        ]
        return [f"Old project folders still hold {len(found)} memory notes. They were left alone."] if found else []

    def _rule_file(self, name: str) -> Path:
        return self.claude_dir / "rules" / f"{name}.md"

    def _ask(self, *argv: str) -> list[Json]:
        return cast("list[Json]", json.loads(self.programs(list(argv))))

    def _markets(self) -> set[object]:
        return {m["name"] for m in self._ask("claude", "plugin", "marketplace", "list", "--json")}

    def _plugins_with_python(self) -> list[str]:
        """Return the installed plugins that start Python and let you name it."""
        found = []
        for plugin in self._ask("claude", "plugin", "list", "--json"):
            folder = plugin.get("readFromFolder") or plugin.get("installPath")
            if folder:
                manifest = files.read_json(Path(str(folder)) / ".claude-plugin" / "plugin.json")
                if "python" in cast("Json", manifest.get("userConfig", {})):
                    found.append(str(plugin["id"]))
        return found

    def _recorded_python(self, plugin: str) -> object:
        path = ("pluginConfigs", plugin, "options", "python")
        record = self.state.settings.get(OPTIONS)
        return next((c.value for c in record.changes if c.path == path), None) if record else None


def _python() -> str:
    """Return this Python, or the one behind it in a virtual environment, which may be deleted."""
    return cast("str", getattr(sys, "_base_executable", "") or sys.executable)


def _uses(marketplace: str, plugins: set[str]) -> bool:
    return any(p.endswith(f"@{marketplace}") for p in plugins)


def _kept(marketplace: str) -> str:
    return f"The marketplace {marketplace} was kept, because another plugin comes from it."


def _names(record: dict[str, SettingsRecord]) -> list[str]:
    return [
        ".".join(c.path) + (f" ({c.value})" if c.kind == "item" else "")
        for r in record.values()
        for c in r.changes
        if c.kind != "group"
    ]


def _both(old: dict[str, SettingsRecord], new: dict[str, SettingsRecord]) -> dict[str, SettingsRecord]:
    """Return the new record, with what only the old one has."""
    both = dict(new)
    for name, record in old.items():
        if name not in new:
            both[name] = record
            continue
        have = {_place(c) for c in new[name].changes}
        both[name] = SettingsRecord(
            new[name].wanted, [*new[name].changes, *(c for c in record.changes if _place(c) not in have)]
        )
    return both


def _place(change: Change) -> object:
    return change.path if change.kind == "value" else (change.path, repr(change.value))


def _comparable(record: dict[str, SettingsRecord]) -> object:
    return [(n, _order_free(r.wanted), _order_free([c.to_json() for c in r.changes])) for n, r in record.items()]


def _order_free(value: object) -> str:
    """Return the same text for settings that differ only in their order."""
    if isinstance(value, dict):
        return "{" + ",".join(sorted(f"{json.dumps(k)}:{_order_free(v)}" for k, v in value.items())) + "}"
    if isinstance(value, list):
        return "[" + ",".join(sorted(_order_free(v) for v in value)) + "]"
    return json.dumps(value)


def _is_set(settings: Json, change: Change) -> bool:
    """Say whether the settings still hold exactly what was added."""
    group: object = settings
    for key in change.path:
        if not isinstance(group, dict) or key not in group:
            return False
        group = group[key]
    return json.dumps(group, sort_keys=True) == json.dumps(change.value, sort_keys=True)
