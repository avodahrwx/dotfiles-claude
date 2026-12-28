# code-quality

After every edit, this formats the file and lints it. When Claude finishes, it checks the types of everything edited in the
session. Problems go back to Claude, which fixes them before you see the result.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install code-quality@avodahrwx
```

It needs Python 3.12 or later. If yours isn't called `python3`, which is usual on Windows, set its name with
`/plugin configure code-quality@avodahrwx`.

## Tools

Install the ones for the languages you use. A missing tool gives one message per session, and its checks are skipped. On
Windows, a tool has to be an `.exe`, so install Biome with winget or its own installer. TypeScript and Prettier may come from npm.

| Files | Formatter | After an edit | When Claude finishes |
| --- | --- | --- | --- |
| Python | ruff | ruff | ty |
| JavaScript, TypeScript, JSON, CSS | Biome, or Prettier if the project uses it | Biome | tsc |
| Markdown | rumdl | rumdl | |
| YAML | Prettier | | |
| Shell | shfmt | ShellCheck | |
| PowerShell | PSScriptAnalyzer | PSScriptAnalyzer | |
| Rust | rustfmt | | Clippy |
| C, C++ | clang-format | | clang-tidy |
| C# | CSharpier | | .NET analyzers and Roslynator |
| Lua | StyLua | luacheck | |
| TOML | Taplo | Taplo | |
| QML | qmlformat | qmllint | |

Roslynator's rules are a separate download. Run `install_roslynator_rules.py` from this folder once to get them.

## How it behaves

- If the project has its own config for a tool, that config counts. Otherwise the strict ones in [`config`](config) do.
- An existing file is formatted only if it was already formatted before the edit. Old code isn't reformatted.
- Claude hears about problems on the lines it changed. Older problems in the file are only counted.
- At the end of a turn, Claude is sent back once for the same problems, so it can't get stuck.

## Options

- `python`: the name or path of Python.
- `trusted_folders`: checking some projects means running their code, such as Rust build scripts, C# builds and Prettier
  plugins. TypeScript may also open network paths that a project names. That happens only for projects in these folders.
  Empty by default, so Clippy, .NET, `tsc`, Prettier and YAML files are skipped until you name a folder. Separate several
  as in `PATH`, with `;` on Windows and `:` elsewhere.
- `qml_import_paths`: extra folders with QML types for qmllint, separated the same way.

Change them in a session with `/plugin configure code-quality@avodahrwx`.

## Limits

- Only edits made with Claude's own edit tools are seen, not files changed by a shell command.
- In a project you don't trust, no code runs, but tools still read the files that its code and configs name, which can be
  on another computer. If you don't want even that, turn the plugin off there.
- Files in Claude's own folder and in the system's temporary folder are skipped.
