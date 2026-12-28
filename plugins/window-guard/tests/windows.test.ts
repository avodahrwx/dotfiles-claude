import { describe, expect, test } from "claude-code/testing";
import type { Shell } from "../hooks/shell.ts";
import { opensWindow } from "../hooks/windows.ts";

const opens = [
  "AutoHotkey64.exe x.ahk",
  '& "C:/Program Files/AutoHotkey/v2/AutoHotkey64_UIA.exe" x.ahk',
  "Start-Process notepad",
  "saps notepad",
  "Invoke-Item x.png",
  "ii x.png",
  "cd x; start x.html",
  "cmd /c start x.html",
  "explorer.exe .",
  "notepad x.txt",
  "open report.html",
  "cd x && open -a Typora a.md",
  "osascript -e 'display dialog \"x\"'",
  "xdg-open x.html",
  "ls | xargs xdg-open",
  'pwsh -NoProfile -c "Start-Process x"',
  "FOO=1 xdg-open x",
];
const quiet = [
  "AutoHotkey64.exe /ErrorStdOut /validate x.ahk",
  "npm start",
  "npm run start now",
  "git commit -m 'start x and open y'",
  "echo open x",
  "systemctl start nginx",
  "python -c 'open(1)'",
  "cat explorer.txt",
  "Start-Process git -NoNewWindow",
  "Start-Process git -WindowStyle Hidden",
  "opencode run x",
  'pwsh -NoProfile -c "Get-Process"',
];

const opensInPowerShell = [
  "$p = Start-Process notepad -PassThru",
  "$null = Start-Process x",
  "[void](Start-Process x)",
  "if (1) { ii . }",
];
const more = [
  "sudo -E open x",
  "timeout 5 xdg-open x",
  "nohup xdg-open x &",
  "gio open x",
  'cmd.exe /c "start x"',
  "cmd /s /c start x",
  "powershell -Command Start-Process notepad",
  "pwsh -NoProfile -Command Invoke-Item x",
  "wsl notepad.exe",
];
const quietText = [
  "python3 - <<'EOF'\nprint(json.load(open('a.json')))\nEOF",
  "cat > n.md <<'EOF'\nStart the server first.\nOpen the page.\nEOF",
  "git commit -F - <<'EOF'\nfix\n\nstart later\nEOF",
  'git commit -m "$(cat <<\'EOF\'\nUse "x" mode\n\nOpen files lazily; start fast\nEOF\n)"',
  "python -c \"print(open('x').read())\"",
  "echo a\n# open b",
];

describe("opensWindow", () => {
  const yes = (command: string, shell: Shell) =>
    test(`yes: ${command}`, () => expect(opensWindow(command, shell)).toBe(true));
  const no = (command: string, shell: Shell) =>
    test(`no: ${command}`, () => expect(opensWindow(command, shell)).toBe(false));
  for (const command of [...opens, ...more]) yes(command, "bash");
  for (const command of opensInPowerShell) yes(command, "powershell");
  for (const command of [...quiet, ...quietText]) no(command, "bash");
  no("Set-Content a.py @'\nd = json.load(open('x'))\n'@", "powershell");
});

const run = { tool: "Bash", command: "xdg-open x.html" } as const;

for (const [answer, runs] of [
  ["Run it", 1],
  ["Don't run it", 0],
  ["wait a minute", 0],
] as const) {
  test(`the answer "${answer}" runs the command ${runs} times`, async ($, on) => {
    let ran = 0;
    let labels: string[] = [];
    on("tool.call", (_, e) => {
      if (e.tool === "AskUserQuestion") {
        const question = e.questions[0];
        labels = question?.options.map((o) => o.label) ?? [];
        return { result: { answers: { [question?.question ?? ""]: answer } } };
      }
      ran += 1;
      return { result: "ran" };
    });
    const result = await $.tool.call(run);
    expect(ran).toBe(runs);
    expect(labels[0]).toBe("Don't run it");
    if (runs === 0) expect(result.deny ?? "").toContain("Ask");
  });
}

test("with nobody to ask, the command doesn't run", async ($, on) => {
  let ran = 0;
  on("tool.call", (_, e) => {
    if (e.tool === "AskUserQuestion") return { deny: "nobody here" };
    ran += 1;
    return { result: "ran" };
  });
  expect((await $.tool.call(run)).deny ?? "").toContain("Ask");
  expect(ran).toBe(0);
});

test("a command that matches the skip option isn't asked about", { options: { skip: "x\\.html" } }, async ($, on) => {
  const tools: string[] = [];
  on("tool.call", (_, e) => {
    tools.push(e.tool);
    return { result: "ran" };
  });
  await $.tool.call(run);
  expect(tools).toEqual(["Bash"]);
});
