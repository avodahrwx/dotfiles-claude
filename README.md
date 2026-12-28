# dotfiles-claude

My Claude Code configuration, split into pieces. Take one, a few or all of them.

Two kinds of piece are here. Plugins add hooks, and Claude Code installs, updates and removes them itself. Rules and
settings can't be shipped in a plugin, so a small script adds those, and it can take them out again.

## Plugins

| Plugin | What it does | Needs |
| --- | --- | --- |
| `code-quality` | Formats and lints every file Claude edits, and checks types when Claude finishes. Problems go back to Claude to fix. | Python 3.12, and the tools for your languages |
| `command-guard` | Stops commands that skip commit signing or Git hooks, force-push the main branch, or delete a home folder. | |
| `doc-preview` | Opens new specs and plans in your Markdown app. | |
| `notify` | Shows a notification when Claude needs you or is done. | Windows, or a terminal that supports them |
| `window-guard` | Asks before a command opens a window, so it can't take the keyboard while you type. | |
| `everything` | Installs the five above. | |

Each one has its own README in [`plugins`](plugins) with its options and limits.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install command-guard@avodahrwx
```

They need Claude Code 2.1.287 or later.

## Rules and settings

| Piece | What it adds |
| --- | --- |
| `decisions-in-specs` | A rule: specs list every decision with its options, and say who made it. |
| `project-checks` | A rule: run the project's own checks before calling code finished. |
| `skill-use` | A rule: use a skill when it fits, not on a small chance that it might. |
| `wsl` | A rule for Windows: run WSL commands from a script file. |
| `autohotkey` | A rule for Windows: AutoHotkey errors go to the console, never to a dialog. |
| `shared-memory` | One memory folder for all projects, and a rule for keeping it tidy. |
| `protect-keys` | Claude can't read SSH, GPG, cloud and package registry credentials with its Read tool. |
| `display` | Full-screen display and full tool output. |
| `skill-listing` | More room for skill descriptions, for people with many skills. |
| `powershell-on-windows` | PowerShell for `!` commands, and Claude's PowerShell tool. |

You can copy any of these by hand from [`pieces`](pieces): a `rule.md` goes in the `rules` folder of Claude's folder, under
a name of your choice, and the contents of a `settings.json` go in yours.

`shared-memory` doesn't move notes you already have, and it doesn't sync them. They can hold private things, so if you want
them on another computer, use a private repository or encrypt them, for example with
[git-crypt](https://github.com/AGWA/git-crypt). [Closeout](https://github.com/avodahrwx/closeout) can check the index.

To keep several computers the same, or to be able to undo it, use the script.

## The setup script

Write down what you want in a file. [`lists/example.toml`](lists/example.toml) shows everything a list can hold.

```shell
git clone https://github.com/avodahrwx/dotfiles-claude
cd dotfiles-claude
python3 setup-claude.py plan ~/my-list.toml
python3 setup-claude.py apply ~/my-list.toml
```

`plan` only shows what would change. `apply` makes the changes, and running it again after you edit the list adds what's new
and removes what's gone. `status` shows what's installed and what you changed since, and `remove <piece>` takes one piece
out. The script needs Python 3.12 or later, `claude` for plugins and `npx` for skills.

What it does with things that were already there:

- A setting that has another value stays as it is, and the script tells you. Use `--replace <setting>` to change it.
- It removes only what it added. If you edited a rule after installing it, the rule stays.
- Before it writes `settings.json`, it keeps a copy in `dotfiles-claude` in Claude's folder.

It uses the folder in `CLAUDE_CONFIG_DIR`, or `~/.claude`.

## Tested on

Windows 11 and Arch Linux by hand, and Windows, Ubuntu and macOS in the automatic checks.

## Development

```shell
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check --error all .
uv run python -m tools.check_repo
claude plugin test plugins/command-guard
```

The last one also works for `doc-preview` and `window-guard`. To try an edit, start one session with
`claude --plugin-dir plugins/<name>`; your other sessions keep the installed version. A changed plugin needs a new version
number and a line in the [changelog](CHANGELOG.md), or nobody gets the change. `command-guard`
and `window-guard` each have a copy of `shell.ts`, because plugins can't share files; change both.

Tests for a program you don't have are skipped by name.

## License

[MIT](LICENSE)
