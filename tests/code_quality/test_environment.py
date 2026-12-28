"""Tests for the plugin's options, and for finding and stopping programs on every system."""

from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

import hook
from conftest import event, write
from cq import checks, formatters, linters
from cq.modes import on_edit
from cq.settings import Settings
from cq.tools import Result, ToolError, find_tool, run

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

PLUGIN = Path(hook.__file__).resolve().parent
OPTIONS = ("TRUSTED_FOLDERS", "QML_IMPORT_PATHS")


@pytest.fixture(autouse=True)
def _no_options(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (*(f"CLAUDE_PLUGIN_OPTION_{o}" for o in OPTIONS), "CLAUDE_PLUGIN_DATA"):
        monkeypatch.delenv(name, raising=False)


def test_no_folder_is_trusted_by_default() -> None:
    s = Settings.from_environment()
    assert s.trusted_roots == ()
    assert s.qml_import_paths == ()


def test_trusted_folders_are_separated_like_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_PLUGIN_OPTION_TRUSTED_FOLDERS", os.pathsep.join(["~/projects", "", f" {tmp_path} "]))
    assert Settings.from_environment().trusted_roots == (Path.home() / "projects", tmp_path)


def test_a_relative_folder_is_never_trusted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_PLUGIN_OPTION_TRUSTED_FOLDERS", os.pathsep.join([".", "projects"]))
    assert Settings.from_environment().trusted_roots == ()


def test_everything_remembered_is_in_the_plugins_data_folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "data"))
    s = Settings.from_environment()
    assert s.state_dir == tmp_path / "data"
    assert s.dotnet_dir.is_relative_to(s.state_dir)
    assert s.roslynator_dir.is_relative_to(s.state_dir)


def test_without_claude_code_the_data_folder_is_the_same(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    data = tmp_path.resolve() / "plugins" / "data" / "code-quality-avodahrwx"
    assert Settings.from_environment().state_dir == data


def test_qml_import_paths_reach_qmllint(repo: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_run(argv: Sequence[str | Path], **_kw: object) -> Result:
        seen.extend(map(str, argv))
        return Result(0, '{"files": []}', "")

    monkeypatch.setattr(linters, "run", fake_run)
    monkeypatch.setattr(linters, "find_tool", lambda *_a, **_k: Path("qmllint"))
    types = repo / "types"
    types.mkdir()
    s = replace(settings, qml_import_paths=(types, repo / "missing"))
    linters.lint_file(write(repo / "a.qml", "Item {}\n"), s, is_new=False)
    assert seen[seen.index("-I") + 1] == str(types)
    assert seen.count("-I") == 1


def test_no_file_names_a_personal_folder() -> None:
    text = "".join(p.read_text(encoding="utf-8") for p in PLUGIN.rglob("*") if p.suffix in {".py", ".ps1", ".json"})
    assert re.findall(r"YASB|\"projects\"", text) == []


@pytest.mark.skipif(os.name == "nt", reason="Windows programs end in .exe")
def test_a_program_without_a_suffix_must_be_executable(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = write(tmp_path / "bin" / "thing", "#!/bin/sh\n")
    monkeypatch.setenv("PATH", str(tool.parent))
    with pytest.raises(ToolError):
        find_tool("thing", settings, repo=None)
    tool.chmod(0o755)
    assert find_tool("thing", settings, repo=None) == tool


def test_a_slow_program_is_stopped_with_its_children(tmp_path: Path) -> None:
    beat = tmp_path / "beat"
    child = f"import time\nwhile True:\n    open({str(beat)!r}, 'a').write('x')\n    time.sleep(0.05)"
    parent = f"import subprocess, sys, time\nsubprocess.Popen([sys.executable, '-c', {child!r}])\ntime.sleep(60)"
    with pytest.raises(ToolError, match="timed out"):
        run([sys.executable, "-c", parent], cwd=tmp_path, timeout=3)
    size = beat.stat().st_size
    assert size > 0
    time.sleep(0.5)
    assert beat.stat().st_size == size


@pytest.mark.parametrize("folder", ["node_modules", "../lib/node_modules"])
def test_prettier_is_found_beside_node_or_in_lib(
    repo: Path, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, folder: str
) -> None:
    node = write(tmp_path / "node" / "bin" / "node.exe", "")
    script = write(node.parent / folder / "prettier" / "bin" / "prettier.cjs", "").resolve()
    monkeypatch.setattr(formatters, "find_tool", lambda *_a, **_k: node)
    assert Path(formatters.PRETTIER.arguments(repo / "a.yaml", None, settings)[0]).resolve() == script


def test_an_old_python_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.TextIOWrapper(io.BytesIO())
    monkeypatch.setattr(sys, "version_info", (3, 11, 0))
    monkeypatch.setattr(sys, "stdout", out)
    hook.main()
    assert isinstance(out.buffer, io.BytesIO)
    message = json.loads(out.buffer.getvalue())["systemMessage"]
    assert "3.12" in message
    assert "python option" in message


def test_the_hooks_use_the_option_and_no_shell() -> None:
    hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
    found = {event: group["hooks"][0] for event, groups in hooks.items() for group in groups}
    assert sorted(found) == ["PostToolUse", "Stop"]
    for entry in found.values():
        assert entry["command"] == "${user_config.python}"
        assert "-I" in entry["args"]
    options = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["userConfig"]
    assert set(options) == {"python", *(o.lower() for o in OPTIONS)}


def test_a_missing_powershell_module_is_named(repo: Path, settings: Settings) -> None:
    script = write(repo.parent / "plugin" / "cq" / "powershell.ps1", "")
    text = (PLUGIN / "cq" / "powershell.ps1").read_text(encoding="utf-8").replace("PSScriptAnalyzer", "NoSuchModule")
    write(script, text)
    s = replace(settings, config_dir=script.parent.parent / "config")
    out = on_edit(event(str(write(repo / "a.ps1", "1\n")), type="create", originalFile=None, structuredPatch=[]), s)
    assert "module NoSuchModule isn't installed" in str(out["systemMessage"])


def tsc(repo: Path, s: Settings) -> list[Path]:
    """Run the check on the project's config and return the configs that TypeScript was given."""
    check = next(c for c in checks.CHECKS if c.name == "tsc")
    seen: list[Path] = []

    def fake_run(argv: Sequence[str | Path], **_kw: object) -> Result:
        seen.append(Path(argv[list(argv).index("-p") + 1]))
        return Result(0, "", "")

    with pytest.MonkeyPatch.context() as m:
        m.setattr(checks, "run", fake_run)
        m.setattr(checks, "find_tool", lambda name, *_a, **_k: Path(name))
        check.run(repo, [repo / "a.ts"], s)
    return seen


@pytest.mark.parametrize("path", ["../other", "/x", "C:/x", "//host/share", r"\\\\host\\share", r"\/\/host/share"])
def test_a_reference_outside_the_project_is_never_opened(repo: Path, settings: Settings, path: str) -> None:
    write(repo.parent / "other" / "tsconfig.json", "{}")
    write(repo / "tsconfig.json", f'{{"references": [{{"path": "./lib"}}, {{"path": "{path}"}}]}}')
    write(repo / "lib" / "tsconfig.json", "{}")
    assert tsc(repo, settings) == [repo / "tsconfig.json", repo / "lib" / "tsconfig.json"]


def test_tsc_is_only_for_trusted_projects(repo: Path, settings: Settings, untrusted_settings: Settings) -> None:
    write(repo / "tsconfig.json", "{}")
    check = next(c for c in checks.CHECKS if c.name == "tsc")
    assert check.root(repo / "a.ts", untrusted_settings) is None
    assert check.root(repo / "a.ts", settings) == repo


def test_typescript_from_npm_runs_through_node(
    repo: Path, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    node = write(tmp_path / "node" / "node", "")
    script = write(node.parent / "node_modules/typescript/bin/tsc", "")
    seen: list[str] = []

    def find(name: str, *_a: object, **_k: object) -> Path:
        if name == "node":
            return node
        raise ToolError(name, "isn't installed")

    def fake_run(argv: Sequence[str | Path], **_kw: object) -> Result:
        seen.extend(map(str, argv))
        return Result(0, "", "")

    monkeypatch.setattr(checks, "find_tool", find)
    monkeypatch.setattr(checks, "run", fake_run)
    write(repo / "tsconfig.json", "{}")
    next(c for c in checks.CHECKS if c.name == "tsc").run(repo, [repo / "a.ts"], settings)
    assert [Path(x) for x in seen[:2]] == [node, script]


def test_a_project_you_do_not_trust_never_chooses_the_toolchain(
    repo: Path, settings: Settings, untrusted_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str | None] = []

    def fake_run(_argv: Sequence[str | Path], *, env: Mapping[str, str], **_kw: object) -> Result:
        seen.append(env.get("RUSTUP_TOOLCHAIN"))
        return Result(0, "x", "")

    monkeypatch.setattr(formatters, "find_tool", lambda *_a, **_k: tmp_path / "rustfmt")
    monkeypatch.setattr(formatters, "run", fake_run)
    for s in (untrusted_settings, settings):
        formatter = formatters.pick_formatter(repo / "a.rs", s)
        assert formatter is not None
        formatter.apply("x", repo / "a.rs", s)
    assert seen == ["stable", None]


def test_a_program_gets_the_extra_environment(tmp_path: Path) -> None:
    code = "import os; print(os.environ['CQ_X'], 'PATH' in os.environ)"
    result = run([sys.executable, "-c", code], cwd=tmp_path, timeout=20, env={"CQ_X": "1"})
    assert result.out.split() == ["1", "True"]
