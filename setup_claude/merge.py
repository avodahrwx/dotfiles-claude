"""Adds settings to existing ones and takes exactly those out again."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Self, cast

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

type Json = dict[str, object]
type Kind = Literal["value", "item", "group"]


@dataclass(frozen=True)
class Change:
    """One thing that was added: a value, an item in a list, or a group or list to hold them."""

    path: tuple[str, ...]
    value: object
    kind: Kind
    replaced: tuple[object, ...] = ()  # the user's own value, if it was replaced

    def to_json(self) -> Json:
        """Return the change as plain data for the record."""
        return {"path": list(self.path), "value": self.value, "kind": self.kind, "replaced": list(self.replaced)}

    @classmethod
    def from_json(cls, data: Mapping[str, object]) -> Self:
        """Read a change back from the record."""
        return cls(
            path=tuple(cast("list[str]", data["path"])),
            value=data["value"],
            kind=cast("Kind", data["kind"]),
            replaced=tuple(cast("list[object]", data["replaced"])),
        )


def same(a: object, b: object) -> bool:
    """Compare as JSON, where `true` and `1` are different."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def add(settings: Json, wanted: Json, *, replace: frozenset[str] = frozenset()) -> tuple[Json, list[Change], list[str]]:
    """Return the new settings, what was added, and the names of values that were already different.

    `replace` names values, such as `env.PORT`, that may be changed.
    """
    new = copy.deepcopy(settings)
    adder = _Adder(replace)
    adder.add(new, wanted, ())
    return new, adder.added, adder.conflicts


class _Adder:
    def __init__(self, replace: frozenset[str]) -> None:
        self.replace = replace
        self.added: list[Change] = []
        self.conflicts: list[str] = []

    def add(self, target: Json, wanted: Json, path: tuple[str, ...]) -> None:
        for key, value in wanted.items():
            here = (*path, key)
            if isinstance(value, (dict, list)) and key not in target:
                target[key] = type(value)()
                self.added.append(Change(here, type(value)(), "group"))
            current = target.get(key)
            if isinstance(value, dict) and isinstance(current, dict):
                self.add(cast("Json", current), cast("Json", value), here)
            elif isinstance(value, list) and isinstance(current, list):
                missing = [x for x in value if not any(same(x, y) for y in current)]
                current.extend(copy.deepcopy(missing))
                self.added.extend(Change(here, x, "item") for x in missing)
            else:
                self._add_value(target, key, value, here)

    def _add_value(self, target: Json, key: str, value: object, here: tuple[str, ...]) -> None:
        old = (target[key],) if key in target else ()
        if old and same(old[0], value):
            return
        name = ".".join(here)
        if old and name not in self.replace:
            self.conflicts.append(name)
            return
        target[key] = copy.deepcopy(value)
        self.added.append(Change(here, value, "value", old))


def remove(settings: Json, changes: Iterable[Change]) -> tuple[Json, list[str]]:
    """Return the settings without these changes, and the names of values someone changed since."""
    new = copy.deepcopy(settings)
    edited: list[str] = []
    for change in reversed(list(changes)):
        parent = _find(new, change.path[:-1])
        key = change.path[-1]
        if parent is None or key not in parent:
            continue
        current = parent[key]
        if change.kind == "item":
            if isinstance(current, list):
                parent[key] = _without(current, change.value)
        elif not same(current, change.value):
            restored = change.replaced and same(current, change.replaced[0])
            if change.kind == "value" and not restored:
                edited.append(".".join(change.path))
        elif change.replaced:
            parent[key] = copy.deepcopy(change.replaced[0])
        else:
            del parent[key]
    return new, edited


def _without(items: list[object], value: object) -> list[object]:
    """Return the list without the last item equal to `value`."""
    for i in range(len(items) - 1, -1, -1):
        if same(items[i], value):
            return items[:i] + items[i + 1 :]
    return items


def _find(settings: Json, path: tuple[str, ...]) -> Json | None:
    group: object = settings
    for key in path:
        if not isinstance(group, dict):
            return None
        group = group.get(key)
    return cast("Json", group) if isinstance(group, dict) else None
