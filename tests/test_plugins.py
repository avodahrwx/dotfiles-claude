"""Tests for plugins, their options and skills, with stand-in programs."""

from __future__ import annotations

import json
import subprocess
import sys
from functools import partial
from typing import TYPE_CHECKING

import pytest

from setup_claude import cli
from setup_claude.setup import Setup, SetupError
from tests.fakes import FakeError, FakePrograms

if TYPE_CHECKING:
    from pathlib import Path

LIST = """
plugins = ["one@av", "two@av"]
[marketplaces]
av = "av/repo"
"""


@pytest.fixture
def programs(tmp_path: Path) -> FakePrograms:
    (tmp_path / "claude").mkdir()
    (tmp_path / "pieces").mkdir()
    return FakePrograms(tmp_path / "claude")


def apply(programs: FakePrograms, text: str) -> list[str]:
    root = programs.claude_dir.parent
    (root / "list.toml").write_text(text, encoding="utf-8")
    plan = Setup(programs.claude_dir, root / "pieces", programs).plan(root / "list.toml")
    plan.apply()
    return plan.notes


def test_marketplaces_come_before_plugins(programs: FakePrograms) -> None:
    apply(programs, LIST)
    assert programs.calls == [
        "claude plugin marketplace add av/repo",
        "claude plugin install one@av",
        "claude plugin install two@av",
    ]


def test_applying_again_runs_nothing(programs: FakePrograms) -> None:
    apply(programs, LIST)
    programs.calls.clear()
    apply(programs, LIST)
    assert programs.calls == []


def test_a_dropped_plugin_is_uninstalled_and_then_its_marketplace(programs: FakePrograms) -> None:
    apply(programs, LIST)
    programs.calls.clear()
    apply(programs, "")
    assert programs.calls == [
        "claude plugin uninstall one@av --prune -y",
        "claude plugin uninstall two@av --prune -y",
        "claude plugin marketplace remove av",
    ]


def test_what_was_already_installed_is_never_removed(programs: FakePrograms) -> None:
    programs.marketplaces.add("av")
    programs.plugins.add("one@av")
    apply(programs, LIST)
    apply(programs, "")
    assert programs.plugins == {"one@av"}
    assert programs.marketplaces == {"av"}


def test_a_bundle_goes_with_its_plugins_and_marketplace(programs: FakePrograms) -> None:
    programs.dependencies["one@av"] = "part@av"
    apply(programs, LIST)
    assert apply(programs, "") == []
    assert programs.plugins == set()
    assert programs.marketplaces == set()


def test_a_marketplace_stays_while_another_plugin_uses_it(programs: FakePrograms) -> None:
    apply(programs, LIST)
    programs.plugins.add("mine@av")
    assert any("av" in note for note in apply(programs, ""))
    assert programs.marketplaces == {"av"}


def test_a_failed_install_can_be_finished(programs: FakePrograms) -> None:
    programs.fail_on = "install two"
    with pytest.raises(FakeError):
        apply(programs, LIST)
    programs.fail_on = ""
    programs.calls.clear()
    apply(programs, LIST)
    assert programs.calls == ["claude plugin install two@av"]
    apply(programs, "")
    assert programs.plugins == set()


def test_options_are_set_once_and_an_edit_is_kept(programs: FakePrograms) -> None:
    text = LIST + '[options."one@av"]\nfolders = "~/projects"\n'
    apply(programs, text)
    settings = programs.claude_dir / "settings.json"
    assert json.loads(settings.read_text())["pluginConfigs"]["one@av"]["options"] == {"folders": "~/projects"}
    programs.calls.clear()
    assert apply(programs, text) == []
    assert programs.calls == []
    settings.write_text(settings.read_text().replace("~/projects", "~/mine"))
    assert "folders" in apply(programs, text)[0]
    assert programs.calls == []


def test_a_changed_option_in_the_list_is_set(programs: FakePrograms) -> None:
    text = LIST + '[options."one@av"]\nfolders = "a"\n'
    apply(programs, text)
    apply(programs, text.replace('"a"', '"b"'))
    settings = json.loads((programs.claude_dir / "settings.json").read_text())
    assert settings["pluginConfigs"]["one@av"]["options"] == {"folders": "b"}


def test_python_is_filled_in_for_plugins_that_need_it(programs: FakePrograms) -> None:
    programs.manifests["one@av"] = {"userConfig": {"python": {"type": "string"}}}
    apply(programs, LIST)
    settings = json.loads((programs.claude_dir / "settings.json").read_text())
    assert settings["pluginConfigs"] == {"one@av": {"options": {"python": getattr(sys, "_base_executable", None)}}}


def test_status_names_a_python_that_does_not_work(programs: FakePrograms) -> None:
    programs.manifests["one@av"] = {"userConfig": {"python": {"type": "string"}}}
    apply(programs, LIST + '[options."one@av"]\npython = "no-such-python"\n')
    lines = Setup(programs.claude_dir, programs.claude_dir.parent / "pieces", programs).status()
    (problem,) = [line for line in lines if "no-such-python" in line]
    assert "(" in problem, "the reason is missing"


def test_auto_update_is_turned_on_for_known_marketplaces(programs: FakePrograms) -> None:
    settings = programs.claude_dir / "settings.json"
    settings.write_text('{"extraKnownMarketplaces": {"av": {"source": {}}}}')
    programs.marketplaces.update({"av", "official"})
    notes = apply(programs, 'auto_update = ["av", "official"]\n[marketplaces]\nav = "av/repo"\nofficial = "o/r"\n')
    assert json.loads(settings.read_text()) == {"extraKnownMarketplaces": {"av": {"source": {}, "autoUpdate": True}}}
    assert "official" in notes[0]


def test_skills_are_added_and_removed(programs: FakePrograms) -> None:
    (programs.claude_dir / "skills/mine").mkdir(parents=True)
    text = '[skills]\nfind = "vercel-labs/skills"\nmine = "a/b"\n'
    apply(programs, text)
    assert programs.calls == ["npx -y skills add vercel-labs/skills -g -a claude-code -s find -y"]
    apply(programs, "")
    assert [p.name for p in (programs.claude_dir / "skills").iterdir()] == ["mine"]


def test_no_program_is_needed_for_pieces_alone(programs: FakePrograms) -> None:
    programs.fail_on = "claude"
    assert apply(programs, "pieces = []\n") == []


def test_a_missing_program_is_reported_before_anything_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    (tmp_path / "pieces").mkdir()
    (tmp_path / "list.toml").write_text(LIST, encoding="utf-8")
    with pytest.raises(SetupError, match="claude"):
        Setup(tmp_path / "claude", tmp_path / "pieces").plan(tmp_path / "list.toml")
    assert not (tmp_path / "claude").exists()


def test_apply_names_a_python_from_another_computer(
    programs: FakePrograms, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    programs.manifests["one@av"] = {"userConfig": {"python": {"type": "string"}}}
    (programs.claude_dir / "settings.json").write_text(
        '{"pluginConfigs": {"one@av": {"options": {"python": "/other/python"}}}}'
    )
    monkeypatch.setattr(cli, "Setup", partial(Setup, programs=programs))
    wanted = programs.claude_dir.parent / "list.toml"
    wanted.write_text(LIST)
    where = ["--claude-dir", str(programs.claude_dir), "--pieces", str(programs.claude_dir.parent / "pieces")]
    assert cli.main(["apply", str(wanted), *where]) == 0
    assert "can't start Python as /other/python" in capsys.readouterr().out


def test_a_wanted_plugin_survives_the_bundle_it_came_with(programs: FakePrograms) -> None:
    programs.dependencies["all@av"] = "one@av"
    apply(programs, LIST.replace('"one@av", "two@av"', '"all@av"'))
    notes = apply(programs, LIST.replace(', "two@av"', ""))
    assert programs.plugins == {"one@av"}
    assert any("one@av" in n for n in notes)
    apply(programs, "")
    assert programs.plugins == set()


def test_a_slow_python_is_not_called_broken(programs: FakePrograms, monkeypatch: pytest.MonkeyPatch) -> None:
    programs.manifests["one@av"] = {"userConfig": {"python": {"type": "string"}}}
    apply(programs, LIST)

    def slow(argv: list[str], **_kw: object) -> None:
        raise subprocess.TimeoutExpired(argv, 20)

    monkeypatch.setattr(subprocess, "run", slow)
    (problem,) = Setup(programs.claude_dir, programs.claude_dir.parent / "pieces", programs).python_problems()
    assert "can't start" not in problem
    assert "20 seconds" in problem
