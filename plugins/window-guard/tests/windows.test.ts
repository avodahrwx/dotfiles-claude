import { describe, expect, test } from "claude-code/testing";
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

describe("opensWindow", () => {
  for (const command of opens) test(`yes: ${command}`, () => expect(opensWindow(command)).toBe(true));
  for (const command of quiet) test(`no: ${command}`, () => expect(opensWindow(command)).toBe(false));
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
