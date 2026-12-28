# notify

Shows a desktop notification when Claude needs your approval, waits for you, or has finished. It names the folder, so you know
which session it was.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install notify@avodahrwx
```

The notification comes from your terminal, so there's nothing else to install. It works in Windows Terminal, iTerm2, WezTerm,
ConEmu, Kitty, Ghostty and Warp. Other terminals get a bell.

## Limits

- Inside tmux or screen you get a bell at most, unless they pass notifications on.
- On Windows it needs Git Bash, which comes with [Git for Windows](https://gitforwindows.org).
- The VS Code terminal and the desktop app don't show these notifications.
