# command-guard

Stops a few shell commands that are rarely what you want. Claude reads why, and what to do instead.

| Rule | What it stops |
| --- | --- |
| `git-bypass` | Skipping commit signing or Git hooks, for example with `--no-verify` or `-c commit.gpgsign=false` |
| `git-pipe` | `git diff` or `git status` piped into `head` or `Select-Object -First`, which can leave a stale `index.lock` |
| `force-push` | A force-push to `main` or `master`, or deleting that branch on the server |
| `delete-root` | Recursively deleting a home folder, a drive or `/` |

It reads the command word by word, so `git commit -m "explain --no-verify"` is fine.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install command-guard@avodahrwx
```

## Options

- `off`: rules to turn off, separated by commas, such as `git-pipe`.
- `extra_pattern`: a regular expression of your own. Commands that match it are stopped.

Change them in a session with `/plugin configure command-guard@avodahrwx`.

## Limits

This catches mistakes. It isn't a security boundary: a command hidden in a script, a variable, an alias or `bash -c "…"` gets
through. A command it can't read, such as one with an unclosed quote, runs. Commands you type yourself with `!` aren't checked.
