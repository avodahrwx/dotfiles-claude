"""Tests for rules and settings: what setup-claude.py adds, keeps, reports and removes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from setup_claude import files
from setup_claude.cli import main
from setup_claude.programs import RealPrograms
from setup_claude.setup import Setup, SetupError
from tests.fakes import FakePrograms


class Computer:
    """A Claude folder, a pieces folder and a list."""

    def __init__(self, root: Path) -> None:
        """Create the folders and three pieces."""
        self.claude = root / "claude folder"
        self.claude.mkdir()
        self.pieces = root / "pieces"
        self.list = root / "list.toml"
        self.programs = FakePrograms(self.claude)
        self.system = "linux"
        self.piece("wsl", rule="Use a file.\n")
        self.piece("display", settings={"tui": "fullscreen", "verbose": True})
        self.piece("both", rule="Both.\n", settings={"dir": "{claude}/x", "permissions": {"deny": ["a", "b"]}})

    def piece(self, name: str, *, rule: str = "", settings: object = None, systems: str = "") -> None:
        """Write a piece."""
        folder = self.pieces / name
        folder.mkdir(parents=True, exist_ok=True)
        if rule:
            (folder / "rule.md").write_text(rule, encoding="utf-8", newline="")
        if settings is not None:
            (folder / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        if systems:
            (folder / "piece.toml").write_text(f"systems = [{systems}]\n", encoding="utf-8")

    def setup(self, replace: frozenset[str] = frozenset()) -> Setup:
        """Start the script as a new run would."""
        return Setup(self.claude, self.pieces, self.programs, replace=replace, system=self.system)

    def apply(self, *pieces: str, replace: frozenset[str] = frozenset()) -> list[str]:
        """Apply a list with these pieces and return the notes."""
        self.list.write_text(f"pieces = {json.dumps(pieces)}\n", encoding="utf-8")
        plan = self.setup(replace).plan(self.list)
        plan.apply()
        return plan.notes

    def write(self, name: str, text: str) -> Path:
        """Write a file in the Claude folder."""
        file = self.claude / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8", newline="")
        return file

    @property
    def settings(self) -> dict[str, object]:
        """Read the settings."""
        return files.read_json(self.claude / "settings.json")

    def snapshot(self) -> dict[str, bytes]:
        """Read every file."""
        return {str(p.relative_to(self.claude)): p.read_bytes() for p in self.claude.rglob("*") if p.is_file()}


@pytest.fixture
def pc(tmp_path: Path) -> Computer:
    return Computer(tmp_path)


def test_apply_adds_rules_and_settings(pc: Computer) -> None:
    pc.apply("wsl", "display")
    assert (pc.claude / "rules/wsl.md").read_text(encoding="utf-8") == "Use a file.\n"
    assert pc.settings == {"tui": "fullscreen", "verbose": True}


def test_applying_again_changes_nothing(pc: Computer) -> None:
    pc.apply("wsl", "display", "both")
    before = pc.snapshot()
    assert pc.apply("wsl", "display", "both") == []
    assert pc.snapshot() == before
    assert pc.setup().plan(pc.list).steps == []


def test_what_the_user_adds_later_is_not_moved_around(pc: Computer) -> None:
    pc.apply("both")
    mine = {"permissions": {"deny": ["a", "mine", "b"]}, "dir": pc.settings["dir"], "z": 1}
    file = pc.write("settings.json", json.dumps(mine))
    before = file.read_bytes()
    pc.apply("both")
    assert file.read_bytes() == before


def test_plan_changes_nothing_and_names_each_step(pc: Computer) -> None:
    pc.list.write_text('pieces = ["wsl", "display"]\n', encoding="utf-8")
    plan = pc.setup().plan(pc.list)
    assert pc.snapshot() == {}
    text = "\n".join(s.text for s in plan.steps)
    assert "wsl" in text
    assert "tui" in text


def test_the_claude_folder_is_filled_in(pc: Computer, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "home", lambda: pc.claude.parent)
    pc.apply("both")
    assert pc.settings == {"dir": "~/claude folder/x", "permissions": {"deny": ["a", "b"]}}


def test_a_rule_file_that_was_there_is_kept(pc: Computer) -> None:
    file = pc.write("rules/wsl.md", "mine")
    notes = pc.apply("wsl")
    assert file.read_text(encoding="utf-8") == "mine"
    assert "wsl.md" in notes[0]
    pc.apply()
    assert file.exists()


def test_an_edited_rule_is_kept_on_update_and_removal(pc: Computer) -> None:
    pc.apply("wsl")
    file = pc.write("rules/wsl.md", "edited")
    pc.piece("wsl", rule="New version.\n")
    assert "edited" in pc.apply("wsl")[0]
    assert any("wsl.md" in line for line in pc.setup().status())
    assert "wsl.md" in pc.apply()[0]
    assert file.read_text(encoding="utf-8") == "edited"


def test_a_new_version_of_a_rule_is_installed(pc: Computer) -> None:
    pc.apply("wsl")
    pc.piece("wsl", rule="New version.\n")
    pc.apply("wsl")
    assert (pc.claude / "rules/wsl.md").read_text(encoding="utf-8") == "New version.\n"


def test_dropping_a_piece_from_the_list_removes_it(pc: Computer) -> None:
    pc.write("settings.json", '{"mine": 1, "permissions": {"deny": ["b"]}}')
    pc.apply("wsl", "both")
    pc.apply("wsl")
    assert pc.settings == {"mine": 1, "permissions": {"deny": ["b"]}}
    assert (pc.claude / "rules/wsl.md").exists()
    assert not (pc.claude / "rules/both.md").exists()


def test_removing_everything_leaves_no_trace_in_the_settings(pc: Computer) -> None:
    pc.piece("other", settings={"permissions": {"deny": ["c"]}})
    pc.apply("both", "other")
    pc.apply("other")
    pc.apply()
    assert pc.settings == {}
    assert not (pc.claude / "rules").exists()


def test_remove_takes_out_one_piece(pc: Computer) -> None:
    pc.apply("wsl", "display", "both")
    pc.setup().remove("both").apply()
    assert pc.settings == {"tui": "fullscreen", "verbose": True}
    assert not (pc.claude / "rules/both.md").exists()
    with pytest.raises(SetupError, match="nope"):
        pc.setup().remove("nope")


def test_a_value_that_was_already_there_stays_after_removal(pc: Computer) -> None:
    pc.write("settings.json", '{"tui": "fullscreen"}')
    pc.apply("display")
    pc.apply()
    assert pc.settings == {"tui": "fullscreen"}


def test_a_different_value_is_kept_and_reported(pc: Computer) -> None:
    pc.write("settings.json", '{"tui": "default"}')
    assert "tui" in pc.apply("display")[0]
    assert pc.settings == {"tui": "default", "verbose": True}


def test_an_edited_value_is_kept_and_reported(pc: Computer) -> None:
    pc.apply("display")
    pc.write("settings.json", '{"tui": "default", "verbose": true}')
    assert "tui" in pc.apply("display")[0]
    assert any("tui" in line for line in pc.setup().status())
    assert "tui" in pc.apply()[0]
    assert pc.settings == {"tui": "default"}


def test_replace_changes_a_value_until_the_piece_is_removed(pc: Computer) -> None:
    pc.write("settings.json", '{"tui": "default"}')
    pc.apply("display", replace=frozenset({"tui"}))
    assert pc.settings == {"tui": "fullscreen", "verbose": True}
    assert pc.apply("display") == []
    assert pc.settings == {"tui": "fullscreen", "verbose": True}
    pc.apply()
    assert pc.settings == {"tui": "default"}


def test_broken_settings_stop_everything(pc: Computer, capsys: pytest.CaptureFixture[str]) -> None:
    file = pc.write("settings.json", '{"tui": ')
    pc.list.write_text('pieces = ["wsl", "display"]\n', encoding="utf-8")
    args = ["apply", str(pc.list), "--claude-dir", str(pc.claude), "--pieces", str(pc.pieces)]
    assert main(args) == 1
    assert "settings.json" in capsys.readouterr().err
    assert file.read_text(encoding="utf-8") == '{"tui": '
    assert not (pc.claude / "rules").exists()


def test_settings_behind_a_link_stay_behind_the_link(pc: Computer) -> None:
    real = pc.claude.parent / "dotfiles.json"
    real.write_text('{"mine": "é"}', encoding="utf-8")
    try:
        (pc.claude / "settings.json").symlink_to(real)
    except OSError:
        pytest.skip("this account can't make symlinks")
    pc.apply("display")
    assert (pc.claude / "settings.json").is_symlink()
    assert json.loads(real.read_text(encoding="utf-8"))["mine"] == "é"
    assert "é" in real.read_text(encoding="utf-8")


def test_the_old_settings_are_backed_up(pc: Computer) -> None:
    pc.write("settings.json", '{"mine": 1}')
    pc.apply("display")
    (backup,) = (pc.claude / "dotfiles-claude/backups").iterdir()
    assert backup.read_text(encoding="utf-8") == '{"mine": 1}'


@pytest.mark.parametrize("fail_at", range(1, 5))
def test_an_interrupted_run_can_be_finished_and_undone(
    pc: Computer, monkeypatch: pytest.MonkeyPatch, fail_at: int
) -> None:
    pc.write("settings.json", '{"mine": 1, "tui": "default"}')
    write, count = files.write, 0

    def failing(path: Path, data: bytes) -> None:
        nonlocal count
        count += 1
        if count == fail_at:
            raise OSError(28, "disk full")
        write(path, data)

    replace = frozenset({"tui"})
    with monkeypatch.context() as m:
        m.setattr(files, "write", failing)
        with pytest.raises(OSError, match="disk full"):
            pc.apply("wsl", "both", "display", replace=replace)
    assert pc.apply("wsl", "both", "display", replace=replace) == []
    assert (pc.claude / "rules/wsl.md").exists()
    assert pc.apply() == []
    assert pc.settings == {"mine": 1, "tui": "default"}
    assert not (pc.claude / "rules").exists()


def test_a_piece_for_another_system_is_skipped(pc: Computer) -> None:
    pc.piece("windows-only", settings={"defaultShell": "powershell"}, systems='"windows"')
    assert "windows-only" in pc.apply("windows-only")[0]
    assert not (pc.claude / "settings.json").exists()
    pc.system = "windows"
    pc.apply("windows-only")
    assert pc.settings == {"defaultShell": "powershell"}


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ('pieces = ["wls"]', "wls"),
        ('peices = ["wsl"]', "peices"),
        ('pieces = "wsl"', "pieces"),
        ('pieces = ["../wsl"]', "../wsl"),
        ("pieces = [", "list.toml"),
        ('plugins = ["x"]', "x"),
        ('plugins = ["x@nowhere"]', "nowhere"),
    ],
)
def test_a_mistake_in_the_list_is_named(pc: Computer, text: str, names: str) -> None:
    pc.list.write_text(text, encoding="utf-8")
    with pytest.raises(SetupError, match=names.replace(".", r"\.")):
        pc.setup().plan(pc.list)


def test_shared_memory_counts_notes_in_other_folders(pc: Computer) -> None:
    pc.piece("shared-memory", settings={"autoMemoryDirectory": "{claude}/projects/_shared/memory"})
    pc.apply("shared-memory")
    for name in ("a/memory/one.md", "a/memory/two.md", "_shared/memory/three.md"):
        pc.write(f"projects/{name}", "x")
    (line,) = [x for x in pc.setup().status() if "note" in x]
    assert "2" in line


def test_main_prints_the_plan(pc: Computer, capsys: pytest.CaptureFixture[str]) -> None:
    pc.list.write_text('pieces = ["wsl"]\n', encoding="utf-8")
    where = ["--claude-dir", str(pc.claude), "--pieces", str(pc.pieces)]
    assert main(["plan", str(pc.list), *where]) == 0
    assert "wsl" in capsys.readouterr().out
    assert main(["apply", str(pc.list), *where]) == 0
    capsys.readouterr()
    assert main(["apply", str(pc.list), *where]) == 0
    assert "Nothing to change" in capsys.readouterr().out
    assert [f.name for f in (pc.claude / "rules").iterdir()] == ["wsl.md"]


def test_a_failed_write_can_be_tried_again(pc: Computer, monkeypatch: pytest.MonkeyPatch) -> None:
    pc.apply("display", "both")
    before = pc.settings
    write = files.write

    def locked(path: Path, data: bytes) -> None:
        if path.name == "settings.json":
            raise PermissionError(path)
        write(path, data)

    with monkeypatch.context() as m:
        m.setattr(files, "write", locked)
        with pytest.raises(PermissionError):
            pc.apply("both")
    assert pc.settings == before
    pc.apply("both")
    assert "tui" not in pc.settings
    pc.apply()
    assert pc.settings == {}


def test_a_run_killed_before_the_write_can_be_undone(pc: Computer, monkeypatch: pytest.MonkeyPatch) -> None:
    pc.apply("display")
    write = files.write

    def killed(path: Path, data: bytes) -> None:
        if path.name == "settings.json":
            monkeypatch.setattr(files, "write", killed_all)
            raise KeyboardInterrupt
        write(path, data)

    def killed_all(_path: Path, _data: bytes) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(files, "write", killed)
    with pytest.raises(KeyboardInterrupt):
        pc.apply()
    monkeypatch.setattr(files, "write", write)
    pc.apply()
    assert pc.settings == {}


def test_a_rules_folder_that_is_a_link_stays(pc: Computer) -> None:
    real = pc.claude.parent / "my rules"
    real.mkdir()
    try:
        (pc.claude / "rules").symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("this account can't make symlinks")
    pc.apply("both")
    pc.apply()
    assert (pc.claude / "rules").is_symlink()
    assert pc.settings == {}


def test_a_damaged_record_is_named(pc: Computer) -> None:
    pc.write("dotfiles-claude/state.json", '{"settings": {"display": {}}}')
    with pytest.raises(SetupError, match=r"state\.json"):
        pc.setup()


def test_a_list_of_pieces_does_not_need_claude(
    pc: Computer, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pc.list.write_text('pieces = ["display"]\n', encoding="utf-8")
    monkeypatch.setenv("PATH", "")
    assert main(["apply", str(pc.list), "--claude-dir", str(pc.claude), "--pieces", str(pc.pieces)]) == 0
    assert capsys.readouterr().err == ""


def test_the_list_may_be_in_the_home_folder(pc: Computer, monkeypatch: pytest.MonkeyPatch) -> None:
    pc.list.write_text('pieces = ["wsl"]\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(pc.list.parent))
    monkeypatch.setenv("USERPROFILE", str(pc.list.parent))
    assert main(["plan", "~/list.toml", "--claude-dir", str(pc.claude), "--pieces", str(pc.pieces)]) == 0


def test_the_usual_folder_is_not_mixed_with_another(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert "CLAUDE_CONFIG_DIR" not in RealPrograms(Path.home() / ".claude").env
    assert RealPrograms(tmp_path / "x").env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "x")
