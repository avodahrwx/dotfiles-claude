# window-guard

Asks you before Claude runs a command that opens a window. A new window takes the keyboard, and whatever you were typing goes
into it.

It knows `start`, `Start-Process`, `Invoke-Item`, `explorer`, `notepad` and AutoHotkey on Windows, `open` and
`osascript` on macOS, and `xdg-open` on Linux. Without an answer, the command doesn't run.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install window-guard@avodahrwx
```

## Options

- `skip`: a regular expression. Commands that match it run without a question, for example `Run-Tests\.ps1`.

## Limits

It goes by the command's name, so a script or a program that opens a window by itself isn't noticed. In `claude -p`, where
nobody can answer, these commands never run.
