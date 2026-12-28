# AutoHotkey: errors to the console, never dialogs

Start every AutoHotkey v2 script you write, run or debug with the header below. It sends errors and warnings to the console
instead of a dialog. A dialog blocks the script, can't be read from a session, and is easy to dismiss by accident.

```ahk
#ErrorStdOut
#Warn All, StdOut
OnError(LogToConsole)

LogToConsole(err, mode) {
    try FileAppend Format("{1}: {2} ({3}:{4}) {5}`n", Type(err), err.Message, err.File, err.Line, err.Extra), "**"
    return 1  ; handled: no dialog
}
```

A script started through ShellExecute has no console. Its output is lost, but there's still no dialog.

Run AutoHotkey from PowerShell. Git Bash turns options such as `/ErrorStdOut` into file paths.
