# WSL: run commands from a script file

In `wsl.exe -- bash -c '…'`, an outer shell expands `$variables` first, so `cd $d` can end up in the home folder. Write the
commands to a file and run that instead.
