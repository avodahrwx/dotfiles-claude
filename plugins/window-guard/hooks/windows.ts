/** Recognizes commands that open a window on Windows, macOS or Linux. */

const OPENERS =
  /^(start|start-process|saps|invoke-item|ii|explorer|notepad|mspaint|open|osascript|xdg-open|autohotkey\w*)(\.exe)?$/i;
/** These run the command inside their quoted argument. */
const SHELLS = /^(pwsh|powershell|cmd|bash|sh|zsh|wsl)(\.exe)?$/i;
/** Checking a script, or a program without a window of its own. */
const QUIET = /\s\/validate\b|\s-NoNewWindow\b|\s-WindowStyle\s+Hidden\b/i;
const PREFIX = /^\s*(&|!|sudo|nohup|env|time|exec|xargs(\s+-\S+)*|cmd(\.exe)?\s+\/{1,2}c|then|do|else|\w+=\S*)\s+/i;
const QUOTED = /"([^"]*)"|'([^']*)'/g;
const MARK = "\u0001";

export function opensWindow(command: string): boolean {
  const texts: string[] = [];
  const plain = command.replace(QUOTED, (_, double?: string, single?: string) => {
    texts.push(double ?? single ?? "");
    return `${MARK}${texts.length - 1}${MARK}`;
  });
  return plain.split(/[;|&(){}\n]+/).some((part) => partOpensWindow(part, texts));
}

function partOpensWindow(part: string, texts: string[]): boolean {
  let rest = part;
  for (let next = rest.replace(PREFIX, ""); next !== rest; next = rest.replace(PREFIX, "")) rest = next;
  const quoted = [...rest.matchAll(new RegExp(`${MARK}(\\d+)${MARK}`, "g"))].map((m) => texts[Number(m[1])] ?? "");
  const word = rest.trim().split(/\s/, 1)[0] ?? "";
  const program = (word.startsWith(MARK) ? (quoted[0] ?? "") : word).replace(/^.*[\\/]/, "");
  if (SHELLS.test(program)) return quoted.some(opensWindow);
  return OPENERS.test(program) && !QUIET.test(rest);
}
