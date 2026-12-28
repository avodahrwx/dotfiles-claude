---
status: approved
---

# dotfiles-claude: a Claude Code configuration in pieces

## Intent

One public GitHub repository holds the Claude Code customizations, as separate pieces. Anyone can install the pieces they
like, and update or remove each one later. The owner's computers install everything from a saved list. When the
configuration changes, one entry changes here, and every computer can pick it up.

### Goals

- A new computer gets the full configuration from one command and a list.
- Someone else can take one piece without the rest, and without running a script if that piece is a plugin.
- Adding, editing or removing a piece is a small change in one place, with a version and a changelog line.
- Removing a piece leaves nothing behind and never touches settings that were already there.

### Not goals

- Syncing sessions, memory, sign-ins or any other private data.
- Installing programs such as ruff or Python. Each piece says what it needs.
- Copying other people's plugins or skills into this repository.

**This would be a failure if** it overwrote someone's settings, published something private, or left two copies of a hook
running.

## Decisions

No open questions. The design was approved on 2026-12-28. The proposed choices are Claude's and stand unless you object.

| #   | Decision                              | Status      | Choice                                            |
| --- | ------------------------------------- | ----------- | ------------------------------------------------- |
| D1  | Operating systems                     | selected    | Windows, macOS and Linux from the start           |
| D2  | Name                                  | selected    | `dotfiles-claude`, with `avodahrwx` as marketplace |
| D3  | Which version your computers run      | selected    | The released one from GitHub                      |
| D4  | Overall approach                      | selected    | Plugins, plus a small setup script                |
| D5  | What other people get                 | selected    | Any pieces they choose                            |
| D6  | Third-party plugins and skills        | proposed    | In the saved list, not in the bundle              |
| D7  | Languages                             | selected    | Mods where they can do the job, Python for the rest |
| D8  | How global rules are installed        | proposed    | One file per topic in Claude's `rules` folder     |
| D9  | Settings that already have a value    | proposed    | Keep the user's value and report it               |
| D10 | Versions                              | proposed    | A version number per plugin, raised on purpose    |
| D11 | What stays private                    | proposed    | See the list in the entry                         |
| D12 | Ideas to take from other configs      | selected    | Command guard, key protection, rules by file type |
| D13 | Our own command guard or an existing one | proposed | Our own, small                                    |
| D14 | The memory system                     | selected    | An optional piece, without any notes              |
| D15 | How rules and settings are grouped    | proposed    | One folder per piece, holding either or both      |
| D16 | How `notify` works                    | selected    | A shell hook, with Windows' own notifications     |
| D17 | How `window-guard` asks               | selected    | A question inside Claude                          |

### D12: Ideas to take from other configs

Looked at on 2026-12-28, by reading only. Star counts are from that day.

| Repository                       | Stars   | What it is                                         | Worth taking                                                   |
| -------------------------------- | ------- | -------------------------------------------------- | -------------------------------------------------------------- |
| trailofbits/claude-code-config   | 2,212   | A security company's settings, rules and advice    | Blocking reads of keys; language rules that load only when needed |
| jarrodwatts/claude-code-config   | 1,071   | A personal config; last changed in January 2026    | Rules by file type                                             |
| sangrokjung/claude-forge         | 912     | 16 agents, 35 commands, 33 skills, 22 hooks        | A test that really installs the plugin, because theirs once failed to load |
| karanb192/claude-code-hooks      | 609     | 22 hooks, each its own plugin                      | The same layout as ours; ideas for the command guard           |
| PaulRBerg/dot-claude             | 82      | A personal config, split into small settings files | A command that shows where the live settings differ            |
| affaan-m/ECC                     | 330,879 | A very large kit for several AI tools              | Only its file list was read; far bigger than we need           |

The first two have no license, so we can use their ideas but not copy their text.

| Option                                                    | Pros                                                  | Cons                                                        |
| --------------------------------------------------------- | ----------------------------------------------------- | ----------------------------------------------------------- |
| **Add the three pieces below** (*selected*)            | Each solves a problem we have, or protects something important | More to build and test before the first release     |
| Move the current setup first, add these later             | Smaller first release                                 | The known problems stay for longer                          |
| Add the agents, commands and skills too                   | The most features                                     | Overlaps with Superpowers and Closeout; fills Claude's context |

1. **Command guard**, a new plugin. It checks shell commands in both Bash and PowerShell before they run. It blocks
   skipping commit signing or commit hooks, force-pushing the main branch, deleting a home or root folder, and piping
   `git diff` or `git status` into `head`. That last one is already forbidden by a rule, yet a search of 53 past sessions
   found about 210 cases in 26 of them, some from before the rule. Anyone can add patterns or turn them off.
2. **Key protection**, a new piece. It stops Claude's file tools from reading SSH, GPG and cloud keys and saved
   logins. It's a guardrail, not a wall: a program that Claude runs can still read them.
3. **Rules by file type.** Claude Code can load a rule only when Claude works on matching files, and the setup script supports
   that. The AutoHotkey rule doesn't use it after all: such a rule loads only for files under the session's folder, and only
   once Claude opens or writes one. It would miss scratch scripts, which are the ones that open error dialogs.

**Left out:** agent teams, extra commands, reminders to use skills, checks for unfinished to-dos, usage logs and comment
checkers. Superpowers, Closeout or Claude Code itself already cover most of them.

**Why:** you approved it; the reasoning is mine. Each piece has to earn its place, because every rule takes up context and every hook adds time.

### D13: Our own command guard or an existing one

| Option                                   | Pros                                                    | Cons                                                          |
| ---------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------- |
| **Our own, small** (*proposed*)          | Covers PowerShell; takes our own patterns               | We maintain it; pattern checks can be fooled                  |
| `guard-pack` from karanb192              | Seven guards, well tested, 38 ms per call by its own measurements | Isn't started for PowerShell commands; needs Node; also blocks Claude from changing its own config |

**Why:** the reasoning is mine. Claude often uses PowerShell here, so a guard that skips it would leave a gap.

### D14: The memory system

| Option                                          | Pros                                                      | Cons                                                              |
| ----------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------------------- |
| **An optional piece, without notes** (*selected*) | A lesson from one project helps in the next; notes stay private | Private work can come up in a public project, so it's off by default |
| Leave it out                                    | Less to explain                                           | A new computer has to be set up by hand                           |
| Sync the notes too                              | Complete                                                  | Private data next to a public repository                          |

`shared-memory` sets one memory folder for all projects and adds the rules for using it: tags, one index line per note, no
duplicates, and a size limit for the index. The script reports notes that are still in old project folders and leaves them
there. The README recommends Closeout, which already checks the index, and shows how to sync notes privately.

**Why:** you approved it; the reasoning is mine.

### D15: How rules and settings are grouped

This replaces the separate `rules` and `settings` folders in the first version of the design.

| Option                                       | Pros                                              | Cons                                      |
| -------------------------------------------- | ------------------------------------------------- | ----------------------------------------- |
| **One folder per piece** (*proposed*)        | One name adds or removes everything a piece needs | One more level of folders                 |
| Separate folders for rules and settings      | Mirrors where they end up                         | `shared-memory` would need two entries    |

**Why:** the reasoning is mine. `shared-memory` needs both a rule and a setting.

### D16: How `notify` works

You approved `notify` as a mod. That turned out not to work: Claude Code doesn't pass its "waiting for you" notifications to
installed mods.

| Option                              | Pros                                               | Cons                                                              |
| ----------------------------------- | -------------------------------------------------- | ----------------------------------------------------------------- |
| **A shell hook that shows a Windows notification on Windows** (*selected*) | Gets every event; nothing to install; works in every Windows terminal | Fixed messages; needs Git Bash on Windows; about 0.3 s per notification; adds a registry key |
| A shell hook that only uses the terminal | One small script for every system               | Shows nothing in Windows Terminal 1.25                            |
| BurntToast on Windows               | Worked before                                      | A module to install; slower to start                              |
| A mod                               | Same language as the other hooks                   | Only knows when a turn ends, not when Claude waits for permission |
| Python                              | Can show Claude's own message                      | Needs Python for three fixed sentences                            |

**Why:** you chose Windows notifications after the terminal-only version showed nothing in Windows Terminal. Making them without
BurntToast is my choice: it keeps what you approved the mods for, which is that nothing has to be installed.

### D17: How `window-guard` asks

| Option                                    | Pros                                                            | Cons                                              |
| ----------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------- |
| **A question inside Claude** (*selected*) | Works on every system; no separate away mode                    | Easier to miss than a box on top of everything    |
| A Windows message box                     | Hard to miss                                                    | Windows only; nobody can click it from a phone    |

"Don't run it" is the first answer, so a stray Enter while you type refuses the command. Without anyone to ask, such as in
`claude -p`, the command is refused.

**Why:** you approved it; the reasoning is mine.

### D1: Operating systems

| Option                                                 | Pros                                   | Cons                                                              |
| ------------------------------------------------------ | -------------------------------------- | ----------------------------------------------------------------- |
| **Windows, macOS and Linux from the start** (*selected*) | Useful to the most people            | Hooks need rewriting; there's no Mac here, so it's tested only by GitHub |
| Windows first, marked per piece                        | Ready soonest; tested where it's used  | Mac and Linux users get only the rules and settings               |

**Why:** you picked this one; no reason given. I had recommended Windows first. GitHub's own computers run the tests on all
three systems. Linux can also be tried here in WSL. What a Mac shows on screen can't be checked until someone tries it, and
the README says so.

### D2: Name

| Option                             | Pros                                           | Cons                                                 |
| ---------------------------------- | ---------------------------------------------- | ---------------------------------------------------- |
| **`dotfiles-claude`** (*selected*) | Fits beside `dotfiles-windows`; a familiar term | Can suggest a personal copy, not something to pick from |
| `claude-setup`                     | Says what it is                                | A common name, so harder to find in a search         |
| `claude-kit`                       | Short; suggests separate pieces                | Less clear about what it does                        |

Plugins get the marketplace name after an `@`, so a piece is installed as `code-quality@avodahrwx`.

**Why:** you picked this one; no reason given.

### D3: Which version your computers run

| Option                                          | Pros                                                          | Cons                                                                |
| ----------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------- |
| **The released one from GitHub** (*selected*)   | A half-finished edit can't reach your sessions; same as everyone else | A change needs a release before it's active everywhere      |
| Your local clone                                | No release needed                                             | Saved script edits run at once in every session, like last time     |

**Why:** you picked this one; no reason given. Mine for recommending it: the first code quality hook went live before its
review, with a bug that could empty files. To try an edit, start one session with `claude --plugin-dir plugins/<name>`;
other sessions keep the released version.

### D4: Overall approach

| Option                                               | Pros                                                               | Cons                                                    |
| ---------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------- |
| **Plugins, plus a small setup script** (*selected*)  | Claude Code handles installs, updates and removal                  | Two mechanisms: plugins can't carry rules or settings   |
| Our own installer for everything                     | One mechanism, full control                                        | Rebuilds what Claude Code already does                  |
| A public chezmoi repository                          | Least new work for you                                             | Everyone else needs chezmoi; awkward with `settings.json` |

**Why:** you picked this one; no reason given. Mine for recommending it was that most of the work is already done by Claude
Code.

### D5: What other people get

| Option                             | Pros                                                | Cons                                              |
| ---------------------------------- | --------------------------------------------------- | ------------------------------------------------- |
| **Pick and choose** (*selected*)   | Useful to people with other tastes; easy to evolve  | More work up front                                |
| The whole setup                    | Simpler to build                                    | Strangers get your tastes along with the useful parts |

**Why:** you picked this one; no reason given.

### D6: Third-party plugins and skills

This changes the sketch you approved, where the bundle also installed third-party plugins.

| Option                                         | Pros                                                       | Cons                                                      |
| ---------------------------------------------- | ---------------------------------------------------------- | --------------------------------------------------------- |
| **In the saved list** (*proposed*)             | Everyone sees and chooses whose code they install          | The bundle alone doesn't recreate your full setup         |
| In the bundle, as dependencies                 | One plugin installs everything                             | An update could bring other authors' code to people who never chose it |

**Why:** the reasoning is mine. Claude Code blocks dependencies on other marketplaces by default for the same reason.

### D7: Languages

A *mod* is a plugin whose hooks are TypeScript that Claude Code runs itself, so nothing has to be installed.

| Option                                     | Pros                                                            | Cons                                                                |
| ------------------------------------------ | --------------------------------------------------------------- | ------------------------------------------------------------------- |
| **Mods where possible, Python for the rest** (*selected*) | Most hooks need nothing installed and start no extra program | Two languages to maintain; mods need Claude Code 2.1.287 or later |
| Python for everything                      | One language and one set of checks                              | Everyone needs Python, under a name that differs between systems; about 73 ms per hook |
| Mods for everything                        | Nothing to install at all                                       | `code-quality` can't send Claude back at the end of a turn; 1,300 tested lines rewritten |
| Node or Bun scripts                        | Fast to start                                                   | Current Claude Code includes neither in a form hooks can use        |

`command-guard`, `window-guard` and `doc-preview` are mods. `code-quality` and the setup script are Python.

**Why:** you approved it; the reasoning is mine. Claude Code doesn't give installed mods the end-of-turn event that
`code-quality` needs, and the setup script has to run outside Claude.

### D8: How global rules are installed

| Option                                                     | Pros                                                    | Cons                                             |
| ---------------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------ |
| **One file per topic in the `rules` folder** (*proposed*)  | Claude Code loads them itself; `CLAUDE.md` stays yours  | Rules live in two places: `rules` and `CLAUDE.md` |
| Marked blocks inside `CLAUDE.md`                           | Everything in one file                                  | Edits a file people write by hand                |

**Why:** the reasoning is mine. Adding and removing a whole file is safer than editing someone's text. A rule
file can also name the file types it's for.

### D9: Settings that already have a value

| Option                                         | Pros                                 | Cons                                             |
| ---------------------------------------------- | ------------------------------------ | ------------------------------------------------ |
| **Keep the user's value** (*proposed*)         | Never overwrites a choice            | The result can differ between computers          |
| Replace it, and restore it on removal          | Same result everywhere               | Surprising; a restored value can be out of date  |

**Why:** the reasoning is mine. It follows DotForge's rule that anything already there belongs to the user. `--replace` changes a
value on request.

### D10: Versions

| Option                                             | Pros                                          | Cons                                            |
| -------------------------------------------------- | --------------------------------------------- | ----------------------------------------------- |
| **A number per plugin, raised on purpose** (*proposed*) | People get finished changes; easy to track | A forgotten bump means nobody gets the change   |
| Every commit is an update                          | Nothing to remember                           | Unfinished work reaches everyone                |

**Why:** the reasoning is mine. An automatic check catches a forgotten bump.

### D11: What stays private

| Option                                       | Pros                                            | Cons                                             |
| -------------------------------------------- | ----------------------------------------------- | ------------------------------------------------ |
| **Leave out personal parts** (*proposed*)    | Safe to publish; useful to others               | Your dotfiles still hold a few Claude files      |
| Publish everything that isn't a secret       | One place for all of it                         | Strangers get rules about your keys and projects |

These stay in your dotfiles or on your computer:

- your profile and sign-ins, and the MCP servers
- your memory notes, and the rules about your signing key and graphify
- the Orca hooks, which Orca installs itself, and the shortcut for its command
- project permission rules, and every setting that reduces permission prompts
- the model, effort and remote control settings

**Why:** the reasoning is mine. The rest is useful to anyone.

## How it works

```text
.claude-plugin/marketplace.json   lists the plugins
plugins/code-quality/             formats, lints and type-checks edited files
plugins/notify/                   notifications when Claude waits or finishes
plugins/command-guard/            blocks known-bad shell commands (D12)
plugins/window-guard/             asks before a command opens a window
plugins/doc-preview/              opens new specs and plans in a Markdown app
plugins/everything/               bundle: depends on the five above
pieces/                           each has a rule.md, a settings.json or both:
                                  decisions-in-specs, project-checks, skill-use, wsl, autohotkey,
                                  shared-memory, display, protect-keys, powershell-on-windows, skill-listing
lists/example.toml                an example of a saved list
setup-claude.py                   installs, updates and removes what a list names
tests/  docs/  CHANGELOG.md  README.md  LICENSE (MIT)
```

### Installing one plugin

No script is needed:

```text
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install code-quality@avodahrwx
```

### The saved list

A TOML file names what a computer should have. Yours lives in your dotfiles; the repository has only an example.

```toml
plugins = ["everything@avodahrwx", "superpowers@claude-plugins-official"]
pieces = ["project-checks", "wsl", "display"]

[marketplaces]
avodahrwx = "avodahrwx/dotfiles-claude"
```

### The setup script

| Command                          | What it does                                                              |
| -------------------------------- | ------------------------------------------------------------------------- |
| `setup-claude.py plan <list>`    | Shows what would change, and changes nothing                              |
| `setup-claude.py apply <list>`   | Makes the computer match the list                                         |
| `setup-claude.py status`         | Shows what's installed, what you edited, and whether Python works         |
| `setup-claude.py remove <piece>` | Removes one piece                                                         |

- It finds Claude's folder through `CLAUDE_CONFIG_DIR`, or uses `~/.claude`.
- Plugins are installed and removed only with `claude plugin` commands.
- It records every file, setting and plugin it adds in `dotfiles-claude/state.json` in Claude's folder. It removes only what
  is in that record. Anything that was there before stays, even if it's the same.
- A rule file or setting that someone changed after installing isn't overwritten or removed. The script reports it.
- In a list, such as blocked files, it adds only the missing entries. In a group, such as `env`, it treats each entry as its own
  setting.
- It backs up `settings.json` before changing it, writes the new version in one step, and stops if the file isn't valid
  JSON.
- Running `apply` twice changes nothing the second time.

### Changes to the existing hooks

Three hooks become mods, `notify` becomes a shell hook, and `code-quality` stays in Python (D7, D16).

- **code-quality:** needs Python 3.12 or later. A `python` option names the program, because its name differs between
  systems, and the setup script fills it in. `trusted_folders` lists the folders whose projects may run code
  or make TypeScript open network paths,
  separated as in `PATH`. It starts
  empty, so by default no project's code runs. Everything it remembers moves to the plugin's data folder. Finding and stopping
  programs gets a macOS and Linux version.
- **notify:** shows a normal Windows notification on Windows, made by Windows PowerShell. On other systems it goes through the
  terminal, which Claude Code supports for hooks (D16).
- **window-guard:** asks inside Claude (D17). The words that skip the question no longer name your own test scripts; they
  become an option.
- **doc-preview:** the program is an option. Without one, it uses Typora if it's there, then the system's default app.

### Your computers

`chezmoi apply` gets the repository and runs `setup-claude.py apply` with your list. The dotfiles stop tracking the hooks, and
`CLAUDE.md` loses the rules that moved. `settings.json` stays tracked as a whole, because Claude Code keeps every setting in
that one file, so values that a piece adds show up there too. Git already ignores the `rules` folder and the record.

The repository's `main` branch holds only finished work. Changes are made on branches.

### Moving over without a gap

1. Build and test everything with a separate, empty Claude folder.
2. Have the hooks reviewed before anything is registered in your real configuration.
3. Publish the repository.
4. Take the old hooks and rules out of your configuration and run `apply` in the same step, so no hook runs twice
   or goes missing. The old files stay in git history.

## Keeping it up to date

- **Add:** create the plugin or piece, add it to the README table and the changelog.
- **Edit:** change it, raise the plugin's version, add a changelog line.
- **Remove:** delete it and note it in the changelog. The next `apply` removes it from computers that have it.
- **Checks on every push:** the tests on Windows, macOS and Linux, `claude plugin validate`, a real install
  of every plugin, a scan for secrets and personal paths, and a check
  that a changed plugin has a new version.

## Checked before building

Tested on 2026-12-28 with Claude Code 2.1.358, in a temporary Claude folder.

| Question                                            | Result                                                                                  |
| --------------------------------------------------- | --------------------------------------------------------------------------------------- |
| Can an option name the program a hook starts?       | Yes, `${user_config.python}` works as `command`                                         |
| How do list options arrive?                         | Joined with commas, and `claude plugin configure` can't set them. So every option is plain text |
| Do plugin commands work without signing in?         | Yes, all of them                                                                        |
| Does removing a bundle remove its plugins?          | With `--prune`, yes, unless `install --config` was used on them. So the setup script writes options into `settings.json` itself |
| Does `npx skills add` follow `CLAUDE_CONFIG_DIR`?   | Yes                                                                                     |

## Testing

- The code quality hook's 115 tests keep passing after the move.
- The mods are tested with `claude plugin test`, which needs no session.
- The setup script is tested in a temporary Claude folder: an empty one, one with existing settings, one with edited rules,
  and one with broken JSON.
- The command guard is tested with commands it must block and similar ones it must allow, in Bash and PowerShell.
- Install everything, remove everything, and compare the folder with how it started.
- A live check: each hook runs once from its installed plugin, on Windows and in WSL.
- A trial on a clean Windows account or virtual machine, following only the README.

## Left to the builder

- The exact settings in each piece, within D11.
- How the script words its messages.
