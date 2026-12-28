#!/bin/sh
# Shows a notification for a Claude Code hook: a Windows one on Windows, elsewhere one that the terminal shows.
# Usage: notify.sh permission|idle|done

case $1 in
  permission) message='Claude needs your approval' ;;
  idle) message='Claude is waiting for you' ;;
  *) message='Claude has finished' ;;
esac

# Only plain characters, so that a folder's name can't end the sequence or break the JSON.
folder=$(printf '%s' "${PWD##*/}" | LC_ALL=C tr -cd 'A-Za-z0-9 ._-')
text="$message${folder:+ in $folder}"

# Windows Terminal ignores the sequences below. WezTerm shows them itself.
if [ "${OS-}" = Windows_NT ] && [ "${TERM_PROGRAM-}" != WezTerm ] &&
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(dirname "$0")/toast.ps1" "$message" "$folder" >/dev/null 2>&1; then
  exit 0
fi

case ${KITTY_WINDOW_ID:+kitty}${TERM_PROGRAM-} in
  kitty*) sequence="\\u001b]99;;$text\\u001b\\\\" ;;
  ghostty | WarpTerminal) sequence="\\u001b]777;notify;Claude Code;$text\\u0007" ;;
  iTerm.app | WezTerm) sequence="\\u001b]9;$text\\u0007" ;;
  *) sequence='\u0007' ;; # a bell, which every terminal knows
esac

printf '{"terminalSequence":"%s"}\n' "$sequence"
