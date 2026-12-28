#!/bin/sh
# Answers a Claude Code hook with a notification for the terminal to show.
# Usage: notify.sh permission|idle|done

case $1 in
  permission) message='Claude needs your approval' ;;
  idle) message='Claude is waiting for you' ;;
  *) message='Claude has finished' ;;
esac

# Only plain characters, so that a folder's name can't end the sequence or break the JSON.
folder=$(printf '%s' "${PWD##*/}" | LC_ALL=C tr -cd 'A-Za-z0-9 ._-')
text="$message${folder:+ in $folder}"

case ${KITTY_WINDOW_ID:+kitty}${TERM_PROGRAM-} in
  kitty*) sequence="\\u001b]99;;$text\\u001b\\\\" ;;
  ghostty | WarpTerminal) sequence="\\u001b]777;notify;Claude Code;$text\\u0007" ;;
  iTerm.app | WezTerm) sequence="\\u001b]9;$text\\u0007" ;;
  *)
    if [ -n "${WT_SESSION-}${ConEmuPID-}" ]; then
      sequence="\\u001b]9;$text\\u0007"
    else
      sequence='\u0007' # a bell, which every terminal knows
    fi
    ;;
esac

printf '{"terminalSequence":"%s"}\n' "$sequence"
