# Changelog

## 2026-12-28

First release.

- code-quality 1.0.0
- command-guard 1.0.0
- doc-preview 1.0.0
- everything 1.0.0
- notify 1.0.0
- window-guard 1.0.0

Later that day, after a security review:

- code-quality 1.0.1: `tsc` only checks projects in `trusted_folders`. A project you don't trust can't choose the Rust
  toolchain any more.
- command-guard 1.0.1: a quoted `>` no longer hides the words after it. A push counts as a push to `main` if an earlier
  branch switch may have failed. Folders on the network are never opened.
- window-guard 1.0.1: reads redirects the same way.
- command-guard 1.0.2: a switch to `main` counts for a later push in any folder. A switch in a pipe or in the background
  doesn't hide the branch from before.
- notify 1.0.1: shows a normal Windows notification on Windows. Windows Terminal ignored the old one, so nothing appeared.
