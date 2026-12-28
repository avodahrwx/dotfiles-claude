# everything

Installs [code-quality](../code-quality), [command-guard](../command-guard), [doc-preview](../doc-preview),
[notify](../notify) and [window-guard](../window-guard) together.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install everything@avodahrwx
```

`claude plugin uninstall everything@avodahrwx --prune` removes them all again. `code-quality` needs Python 3.12 or later; set its
`python` option if yours isn't called `python3`, with `/plugin configure code-quality@avodahrwx`.
