# Code checks: the project has the final say

If a project has its own full lint or format check (a script, pre-commit, or the commands its CI runs), run it once before
calling code work finished, and fix what your changes caused. The project's rules win over global ones.
