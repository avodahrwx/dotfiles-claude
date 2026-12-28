# notify

Shows a desktop notification when Claude needs your approval, waits for you, or has finished. It names the folder, so you know
which session it was.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install notify@avodahrwx
```

There's nothing else to install. On Windows it's a normal Windows notification from "Claude Code", whichever terminal you use.
On other systems the terminal shows it, which works in iTerm2, WezTerm, Kitty, Ghostty and Warp. Other terminals get a bell.

## Limits

- Inside tmux or screen you get a bell at most, unless they pass notifications on.
- On Windows it needs Git Bash, which comes with [Git for Windows](https://gitforwindows.org).
- Do Not Disturb on Windows hides the notifications, but keeps them in the notification center.
- To show its name, it adds one registry key for your account, which stays when you remove the plugin:
  `HKCU\Software\Classes\AppUserModelId\avodahrwx.ClaudeCode.Notify`.
- In WSL you get a bell in Windows Terminal.
- On macOS and Linux, the VS Code terminal and the desktop app don't show these notifications.
