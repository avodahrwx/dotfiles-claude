# dotfiles-claude implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development to
> implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One public repository that installs, updates and removes each piece of a Claude Code configuration on Windows,
macOS and Linux.

**Architecture:** The repository is a plugin marketplace. Hooks are plugins that Claude Code installs itself. Rules and
settings are pieces that `setup-claude.py` adds from a saved list, keeping a record so it can remove exactly what it added.

**Tech stack:** TypeScript mods (Claude Code 2.1.287+), tested with `claude plugin test`; Python 3.12+, standard library only,
for `code-quality` and the setup script; pytest, ruff, ty, Biome and tsc for checks; GitHub Actions.

**Spec:** `docs/specs/2026-12-28-dotfiles-claude-design.md` (read it with this plan)

## Global constraints

- Nothing touches the real Claude folder before Task 11. Until then, every `claude` command runs with `CLAUDE_CONFIG_DIR` set
  to a temporary folder, and every test uses one too.
- Hooks never fail an action because of their own bug. A crash gives one message.
- Each plugin is complete in its own folder: Claude Code copies only that folder. A mod's tests are in its own `tests/`, because
  `claude plugin test` loads them from there. Python tests are in the repository's `tests/`.
- Mods are never written under Claude's `dev-mods` folder, which would load them into running sessions.
- No text is copied from trailofbits/claude-code-config or jarrodwatts/claude-code-config: neither has a license.
- No user names, personal paths or private project names in any file.
- `code-quality` uses the exec form (`command` + `args`), so no shell is involved.
- Code passes `ruff check`, `ruff format --check` and `ty check --error all` with the code quality hook's own rules. TypeScript passes Biome,
  `tsc` in strict mode and `claude plugin validate`.
- Commits are signed, made from PowerShell, and batched. Nothing is pushed before Task 10.

## Review focus

- Settings the user already had, with the same value as ours: removing the piece must leave them.
- A commit message or a file's text that only mentions a blocked command: the command guard must let it through.
- Python missing or too old: Claude must keep working, and `status` must say what's wrong.
- `apply` stopped halfway: running it again must finish the job.
- Folders with spaces, and a Claude folder reached through a junction or symlink: files must land in the right place, and the
  link must survive.

---

### Task 1: Test the assumptions

**Files:** none kept; results go into the spec as a table named "Checked before building".

Use a scratch marketplace with one tiny plugin, added from a local folder.

- [ ] **Step 1:** Does `${user_config.python}` work as a hook's `command`? The documentation pages disagree. If it doesn't, find
  the start command that works on all three systems, and update the spec.
- [ ] **Step 2:** What does a hook receive for a `multiple` option such as `trusted_folders`? Record the exact text.
- [ ] **Step 3:** Do `claude plugin marketplace add`, `install --config`, `uninstall` and `validate` work without signing in? The
  automatic checks depend on it.
- [ ] **Step 4:** Does uninstalling a bundle with `--prune` remove the plugins it brought?
- [ ] **Step 5:** Does `npx skills add` follow `CLAUDE_CONFIG_DIR`? If not, third-party skills are described in the README instead
  of handled by the script, and the spec says so.
- [ ] **Step 6:** Does a notification sent through `terminalSequence` appear in Windows Terminal? The user has to look at the
  screen for this one: ask first.

### Task 2: Repository and automatic checks

**Files:**

- Create: `pyproject.toml`, `LICENSE`, `.gitignore`, `.gitattributes`, `CHANGELOG.md`, `.claude-plugin/marketplace.json`
- Create: `tools/check_repo.py`, `.github/workflows/check.yml`
- Test: `tests/test_check_repo.py`

**Interfaces:**

- Produces: `check_repo.personal_paths(files) -> list[str]`, `check_repo.missing_bumps(base: str) -> list[str]`,
  `check_repo.unlisted(root: Path) -> list[str]`
- [ ] **Step 1: Write the failing tests**
  - `personal_paths` reports `C:\Users\someone\x`, `/home/someone/x` and `/Users/someone/x`, and allows `~/x` and `/home/runner`.
  - `missing_bumps` reports a plugin whose files changed since `base` while its `version` didn't, and accepts one with a new
    version and a changelog line.
  - `unlisted` reports a plugin folder that's missing from `marketplace.json`, and a piece missing from the README table.
- [ ] **Step 2:** Run `pytest -q tests/test_check_repo.py`. Expected: FAIL, no module.
- [ ] **Step 3:** Implement. The marketplace is named `avodahrwx`; every plugin has a relative `source`.
- [ ] **Step 4:** Run the tests again. Expected: PASS.
- [ ] **Step 5:** Write the workflow: a matrix of `windows-latest`, `macos-latest` and `ubuntu-latest`, with Python 3.12 and the
  newest version. It runs the tests, ruff, ty, `check_repo.py`, gitleaks, `claude plugin validate`, and an install and uninstall
  of every plugin.

### Task 3: Merging and removing settings

**Files:**

- Create: `setup_claude/__init__.py`, `setup_claude/merge.py`
- Test: `tests/test_merge.py`

**Interfaces:**

- Produces: `Change(path: tuple[str, ...], value: object, kind: Literal["value", "item"])`,
  `add(settings: dict, wanted: dict) -> tuple[dict, list[Change], list[str]]` (new settings, what was added, conflicts),
  `remove(settings: dict, changes: list[Change]) -> tuple[dict, list[str]]` (new settings, what the user had edited)

- [ ] **Step 1: Write the failing tests**

```python
def test_existing_value_is_kept_and_reported():
    new, added, conflicts = add({"tui": "default"}, {"tui": "fullscreen"})
    assert (new, added, conflicts) == ({"tui": "default"}, [], ["tui"])


def test_equal_value_is_not_recorded():
    assert add({"verbose": True}, {"verbose": True})[1:] == ([], [])


def test_groups_and_lists_are_merged():
    new, _, _ = add({"env": {"A": "1"}, "l": ["x"]}, {"env": {"B": "2"}, "l": ["x", "y"]})
    assert new == {"env": {"A": "1", "B": "2"}, "l": ["x", "y"]}


def test_add_then_remove_gives_the_original():
    before = {"permissions": {"deny": ["x"]}}
    new, added, _ = add(before, {"permissions": {"deny": ["x", "y"]}, "env": {"B": "2"}})
    assert remove(new, added) == (before, [])


def test_edited_value_is_left_alone():
    _, added, _ = add({}, {"tui": "fullscreen"})
    assert remove({"tui": "default"}, added) == ({"tui": "default"}, ["tui"])
```

- [ ] **Step 2:** Run them. Expected: FAIL. **Step 3:** Implement as pure functions; inputs are never changed, and groups that
  become empty are removed only if we created them. **Step 4:** Run them. Expected: PASS.

### Task 4: The setup script

**Files:**

- Create: `setup-claude.py`, `setup_claude/{state,pieces,plugins,cli}.py`, `lists/example.toml`
- Test: `tests/test_setup.py`, `tests/test_plugins.py`

**Interfaces:**

- Consumes: `add`, `remove`, `Change`
- Produces: `State.load(claude_dir) / .save()`, `Plan` (a list of steps with a one-line description each),
  `make_plan(list_file, claude_dir) -> Plan`, `Plan.apply()`, `main(argv) -> int`
- A piece's `settings.json` may use `{claude}` for Claude's folder, and may name its systems in `piece.toml`
  (`systems = ["windows"]`).
- [ ] **Step 1: Write the failing tests**, each in a temporary Claude folder:
  - `apply` on an empty folder creates the rule files, `settings.json` and the record; a second `apply` changes no file.
  - `plan` changes nothing, and lists the same steps that `apply` then takes.
  - A rule file with the same name that was already there is kept and reported.
  - A rule file edited after installing is kept on update and on removal, and `status` lists it.
  - Dropping a piece from the list removes it on the next `apply`; `remove <piece>` removes one at once.
  - Broken JSON stops the script with exit code 1, and the file is unchanged byte for byte.
  - `settings.json` reached through a symlink is still a symlink afterwards. A backup exists.
  - An error halfway leaves a record of what was done, and the next `apply` finishes.
  - An unknown piece or a misspelled key in the list is an error that names it.
  - `--replace tui` changes an existing value.
- [ ] **Step 2:** Run them. Expected: FAIL. **Step 3:** Implement.
- [ ] **Step 4: Plugins, test first**, with a fake `claude` program that records its arguments: marketplaces are added before
  installs, only plugins in the record are uninstalled, a plugin that was already installed isn't recorded, and `python` is set to
  the running Python. `status` names missing programs and a Python that's too old.
- [ ] **Step 5:** Run all tests. Expected: PASS.

### Task 5: The pieces

**Files:**

- Create: `pieces/{decisions-in-specs,project-checks,skill-use,wsl,autohotkey}/rule.md`
- Create: `pieces/shared-memory/{rule.md,settings.json}`
- Create: `pieces/{display,protect-keys,powershell-on-windows,skill-listing}/settings.json`, and `piece.toml` where a piece works
  on only one system
- Test: `tests/test_pieces.py`
- [ ] **Step 1: Write the failing tests:** every piece has a rule or settings, applies to an empty folder, and leaves nothing
  after removal. No settings contain `model`, `effortLevel`, `autoMode`, `defaultMode`, `skipDangerousModePermissionPrompt` or
  `remoteControlAtStartup`.
- [ ] **Step 2:** Write the rules from the current global `CLAUDE.md`, reworded for any reader. Settings values:
  - `display`: `tui` fullscreen, `verbose` true
  - `skill-listing`: `skillListingMaxDescChars` 2048, `skillListingBudgetFraction` 0.02
  - `powershell-on-windows`: `defaultShell` powershell, `env.CLAUDE_CODE_USE_POWERSHELL_TOOL` "1"; Windows only
  - `shared-memory`: `autoMemoryDirectory` `{claude}/projects/_shared/memory`
  - `protect-keys`: `permissions.deny` entries for reading `~/.ssh`, `~/.gnupg`, `~/.aws`, `~/.azure`, `~/.kube`, `~/.config/gh`,
    `~/.git-credentials`, `~/.docker/config.json`, `~/.npmrc` and `~/.pypirc`
- [ ] **Step 3:** `status` counts notes in other project folders when `shared-memory` is on; add a test for it.
- [ ] **Step 4:** Run the tests. Expected: PASS. Check in a temporary folder that signed commits and `gh` still work with
  `protect-keys` on.

### Task 6: code-quality

**Files:**

- Create: `plugins/code-quality/` from the dotfiles' `linked/claude/hooks/code-quality/` (without tests), plus
  `.claude-plugin/plugin.json`, `hooks/hooks.json`, `README.md`
- Create: `plugins/code-quality/install_roslynator_rules.py`, replacing the PowerShell script
- Test: `tests/code_quality/`, from the existing tests

**Interfaces:**

- Options: `python`, `trusted_folders`, `qml_import_paths` (both separated as in `PATH`)
- Produces: `Settings.from_environment()`, replacing `Settings.default()`
- [ ] **Step 1:** Move the files and make the existing 115 tests pass unchanged on Windows.
- [ ] **Step 2: Write failing tests:** trusted folders come from the option and are empty by default; state goes to
  `CLAUDE_PLUGIN_DATA`; YASB's folders are used only through `qml_import_paths`; a program is found without `.exe` on macOS and
  Linux, and never inside the repo; a program that runs too long is stopped together with its children on every system.
- [ ] **Step 3:** Implement. On macOS and Linux, programs start in their own session and the whole group is stopped.
- [ ] **Step 4:** Tests that need a missing program are skipped and named. On the Windows computer: 0 skipped. In the automatic
  checks: ruff, ty, Biome, rumdl, shellcheck, shfmt and pwsh must be there, or the run fails.
- [ ] **Step 5:** Run the tests on Windows and in WSL. Expected: PASS on both.

### Task 7: command-guard

**Files:**

- Create: `plugins/command-guard/{hooks/register.ts,hooks/guard.ts,hooks/hooks.json,README.md,.claude-plugin/plugin.json}`
- Test: `plugins/command-guard/tests/guard.test.ts`

**Interfaces:**

- Produces: `split(command: string, shell: 'bash' | 'powershell'): string[][][]` (commands, each a pipeline of word lists),
  `check(command, shell, options: { branch?: string; extra: string[]; off: string[] }): string | undefined` (the reason)
- Options: `off` (rule names, separated by commas), `extra_pattern` (one regular expression)

`split` drops heredoc bodies and here-strings, then cuts at `;`, `&&`, `||`, `&` and new lines outside quotes, then at `|`. Rules
look only at words, so text inside a quoted argument never triggers one.

- [ ] **Step 1: Write the failing tests**, one table per rule, for both shells:

| Rule          | Must block                                                                 | Must allow                                                       |
| ------------- | -------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `git-bypass`  | `git -c commit.gpgsign=false commit`, `git commit --no-verify`, `git commit --no-gpg-sign` | `git commit -m "explain --no-verify"`              |
| `git-pipe`    | `git diff \| head`, `git -C x status \| head -5`, `git diff \| Select-Object -First 5` | `git --no-optional-locks diff \| head`, `git log \| head` |
| `force-push`  | `git push --force origin main`, `git push -f` while on `main`, `git push origin +main` | `git push --force-with-lease origin topic`            |
| `delete-root` | `rm -rf ~`, `rm -rf /`, `rm -rf "$HOME"/*`, `Remove-Item C:\ -Recurse -Force` | `rm -rf build`, `rm -rf ~/projects/x/build`                   |

  Also: a command that can't be parsed is allowed; an invalid extra pattern gives one warning; each reason says what to do instead.

- [ ] **Step 2:** Run them. Expected: FAIL. **Step 3:** Implement; the hook is on `tool.call` for Bash, PowerShell and Monitor. **Step 4:** Expected: PASS.
- [ ] **Step 5:** Run `check` over the shell commands from past sessions, on this computer only, and read every block. Only totals
  leave the computer. Fix each wrong block with a test.

### Task 8: notify and doc-preview

**Files:**

- Create: `plugins/notify/{hooks/hooks.json,notify.sh,README.md,.claude-plugin/plugin.json}`
- Create: `plugins/doc-preview/{hooks/register.ts,hooks/preview.ts,hooks/hooks.json,README.md,.claude-plugin/plugin.json}`
- Test: `tests/test_notify.py`, `plugins/doc-preview/tests/preview.test.ts`
- [ ] **Step 1: Write the failing tests**
  - notify: a permission prompt, an idle prompt and a finished turn each give valid JSON with their own message; the sequence fits
    the terminal (OSC 9, 99 or 777); a folder name with quotes or control characters can't break the JSON or end the sequence.
  - doc-preview: opens a `.md` file in `specs/`, `plans/` or named `*-design.md`, and nothing else; the program comes from the
    option, then Typora, then the system's default app; a failed edit opens nothing; a missing program gives no error.
- [ ] **Step 2:** Implement, using Task 1's result for Windows. doc-preview starts the program detached, so closing Claude doesn't
  close it, and doesn't wait for it.
- [ ] **Step 3:** Run the tests. Expected: PASS.

### Task 9: window-guard, the bundle and the README

**Files:**

- Create: `plugins/window-guard/{hooks/register.ts,hooks/windows.ts,hooks/hooks.json,README.md,.claude-plugin/plugin.json}`
- Create: `plugins/everything/.claude-plugin/plugin.json`, `README.md`
- Test: `plugins/window-guard/tests/windows.test.ts`
- [ ] **Step 1: Write the failing tests:** Windows, macOS (`open`, `osascript`) and Linux (`xdg-open`) commands that open a window
  are recognized; the skip words come from the option; "Don't run it" is the first answer; only "Run it" lets the command run;
  a dismissed question refuses it, and so does having nobody to ask.
- [ ] **Step 2:** Implement with `$.ui.ask` in a `tool.call` hook, with a `.catch` that refuses.
- [ ] **Step 3:** The bundle depends on the five plugins and holds nothing else.
- [ ] **Step 4:** Write the README: install one piece, use a list, options, what each piece needs, updating, removing, private notes,
  and what nobody has checked on a Mac. Run it through the humanizer skill.
- [ ] **Step 5:** Install everything and remove everything in a temporary folder on Windows and in WSL, and compare it with the start.

### Task 10: Review and publish

- [ ] **Step 1:** Run the full checks. Then one fresh reviewer reads the whole branch with the spec and the review focus above.
- [ ] **Step 2:** Fix what matters, each with a test that failed first.
- [ ] **Step 3:** Commit, signed. Ask the user to unlock GPG if needed.
- [ ] **Step 4:** Create the public repository `avodahrwx/dotfiles-claude`, push, and wait until the checks pass on all three systems.

### Task 11: Switch the main computer

**Files (dotfiles repository):**

- Create: `home/dot_config/dotfiles-claude/list.toml`, `home/.chezmoiscripts/run_onchange_after_45-claude.ps1.tmpl`
- Modify: `home/.chezmoiexternal.toml.tmpl`, `home/.chezmoidata/packages.yaml` (the Roslynator path), `linked/claude/CLAUDE.md`,
  `linked/claude/settings.json`, the dotfiles' `CLAUDE.md`
- Delete: `linked/claude/hooks/`
- [ ] **Step 1:** Show the user `setup-claude.py plan` against the real configuration, and wait for approval.
- [ ] **Step 2:** Back up `settings.json`. In one step, remove the old hook entries and moved rules, and run `apply`. The user's own
  uncommitted changes and the Orca hooks stay.
- [ ] **Step 3:** In a new session, check that each hook runs once and the end-of-turn check still works. If something fails,
  restore the backup.
- [ ] **Step 4:** Commit only these lines in the dotfiles. Update the memory notes about the hook. Don't run `chezmoi apply` without
  asking.

### Task 12: Trial and close-out

- [ ] **Step 1:** Follow only the README in a clean Linux user in WSL, and on a clean Windows account if the user agrees to create one.
- [ ] **Step 2:** Close out with the closeout skill.
