/** Recognizes commands that open a window on Windows, macOS or Linux. */
import { commands, program, type Shell } from "./shell.ts";

const OPENERS =
  /^(start|start-process|saps|invoke-item|ii|explorer|notepad|mspaint|open|osascript|xdg-open|autohotkey\w*)$/;

export function opensWindow(command: string, shell: Shell): boolean {
  return commands(command, shell).some(({ parts }) => parts.some((words) => isOpener(words) && !isQuiet(words)));
}

function isOpener(words: string[]): boolean {
  const name = program(words);
  return OPENERS.test(name) || (name === "gio" && words[1] === "open");
}

/** Checking a script, or starting a program without a window of its own. */
function isQuiet(words: string[]): boolean {
  return words.some(
    (w, i) =>
      /^(\/validate|-NoNewWindow)$/i.test(w) || (/^-WindowStyle$/i.test(w) && /^Hidden$/i.test(words[i + 1] ?? "")),
  );
}
