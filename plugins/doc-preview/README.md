# doc-preview

Opens a spec or plan in your Markdown app whenever Claude writes or edits it, so you can read it while Claude works.

It looks at `.md` files in a folder named `specs` or `plans`, and at files whose name ends in `-design.md`.

```shell
claude plugin marketplace add avodahrwx/dotfiles-claude
claude plugin install doc-preview@avodahrwx
```

## Options

- `program`: the app's name or path. If it's empty, that's [Typora](https://typora.io) if you have it, or else the app
  your system uses for `.md` files.

An app that isn't found is ignored without a message. If you also use `window-guard`, it doesn't ask about these windows.
