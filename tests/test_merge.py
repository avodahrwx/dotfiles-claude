"""Tests for merging settings and taking them out again."""

from __future__ import annotations

import copy

from setup_claude.merge import Change, add, remove


def test_existing_value_is_kept_and_reported() -> None:
    assert add({"tui": "default"}, {"tui": "fullscreen"}) == ({"tui": "default"}, [], ["tui"])


def test_equal_value_is_not_recorded() -> None:
    assert add({"verbose": True}, {"verbose": True})[1:] == ([], [])


def test_true_and_one_are_different_values() -> None:
    assert add({"verbose": 1}, {"verbose": True})[2] == ["verbose"]


def test_groups_and_lists_are_merged() -> None:
    new, _, _ = add({"env": {"A": "1"}, "l": ["x"]}, {"env": {"B": "2"}, "l": ["x", "y"]})
    assert new == {"env": {"A": "1", "B": "2"}, "l": ["x", "y"]}


def test_a_group_where_a_value_stands_is_a_conflict() -> None:
    assert add({"env": "odd"}, {"env": {"B": "2"}}) == ({"env": "odd"}, [], ["env"])


def test_add_then_remove_gives_the_original() -> None:
    before: dict[str, object] = {"permissions": {"deny": ["x"]}}
    new, added, _ = add(before, {"permissions": {"deny": ["x", "y"]}, "env": {"B": "2"}})
    assert remove(new, added) == (before, [])


def test_an_empty_group_that_was_there_before_stays() -> None:
    before: dict[str, object] = {"env": {}, "permissions": {"deny": []}}
    new, added, _ = add(before, {"env": {"B": "2"}, "permissions": {"deny": ["y"]}})
    assert remove(new, added) == (before, [])


def test_a_group_with_something_new_from_the_user_stays() -> None:
    new, added, _ = add({}, {"env": {"B": "2"}})
    new["env"] = {"B": "2", "MINE": "1"}
    assert remove(new, added) == ({"env": {"MINE": "1"}}, [])


def test_edited_value_is_left_alone() -> None:
    _, added, _ = add({}, {"tui": "fullscreen"})
    assert remove({"tui": "default"}, added) == ({"tui": "default"}, ["tui"])


def test_a_value_the_user_already_deleted_is_no_problem() -> None:
    _, added, _ = add({}, {"tui": "fullscreen", "l": ["x"]})
    assert remove({}, added) == ({}, [])


def test_inputs_are_not_changed() -> None:
    settings: dict[str, object] = {"env": {"A": "1"}, "l": ["x"]}
    before = copy.deepcopy(settings)
    new, added, _ = add(settings, {"env": {"B": "2"}, "l": ["y"]})
    remove(new, added)
    assert settings == before


def test_replace_takes_over_a_value_and_removal_gives_it_back() -> None:
    new, added, conflicts = add({"tui": "default"}, {"tui": "fullscreen"}, replace=frozenset({"tui"}))
    assert (new, conflicts) == ({"tui": "fullscreen"}, [])
    assert remove(new, added) == ({"tui": "default"}, [])


def test_changes_survive_json() -> None:
    _, added, _ = add({"tui": "default"}, {"env": {"B": "2"}, "l": ["y"], "tui": "x"}, replace=frozenset({"tui"}))
    assert [Change.from_json(c.to_json()) for c in added] == added
