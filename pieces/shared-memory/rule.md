# Memory: one shared folder, tagged by project

All sessions share one memory folder, whatever folder they start in.

- Tag every memory with `projects: [name, …]` under `metadata`. Use the project the memory is _about_, not the folder the
  session started in. Use `[global]` for rules that apply everywhere.
- List it in `MEMORY.md` once, under its main project's heading. Add a heading for a new project.
- When the work moves to another project, check that project's section and read the notes that apply.
- Before adding a memory, look for an existing one in every section, and extend its tags instead of copying it.
- Notes about one project may be private. Don't bring them into another project's files, commits or public text.
- Only the first 200 lines or 25 KB of `MEMORY.md` load. Warn the user when a write takes it past 160 lines or 20 KB. Fix it
  by merging or retiring notes, or by moving a large project's lines to an index file of its own, linked from `MEMORY.md`.
