import { describe, expect, type TestBody, test } from "claude-code/testing";
import { isDoc, openers } from "../hooks/preview.ts";

describe("isDoc", () => {
  for (const path of ["/r/docs/specs/a.md", "C:\\r\\docs\\plans\\a.md", "/r/x-design.md", "specs/a.MD"])
    test(`yes: ${path}`, () => expect(isDoc(path)).toBe(true));
  for (const path of ["/r/README.md", "/r/specs/a.ts", "/r/myspecs/a.md", "/r/design.md.txt"])
    test(`no: ${path}`, () => expect(isDoc(path)).toBe(false));
});

describe("openers", () => {
  test("the chosen app comes first and alone", () => {
    expect(openers("/a b.md", "macos", "Marked 2").map((o) => o.argv)).toEqual([["open", "-a", "Marked 2", "/a b.md"]]);
  });
  test("Typora comes before the default app", () => {
    expect(openers("/a.md", "macos", "").map((o) => o.argv)).toEqual([
      ["open", "-a", "Typora", "/a.md"],
      ["open", "/a.md"],
    ]);
    expect(openers("/a.md", "linux", "").at(-1)?.argv).toContain("xdg-open");
  });
  test("Windows gets the path outside the command, so no character in it can run", () => {
    const [first] = openers("C:\\a & b'.md", "windows", "");
    expect(first?.argv.join(" ")).not.toContain("a & b");
    expect(first?.env?.DOC_PREVIEW_FILE).toBe("C:\\a & b'.md");
  });
});

const write = { tool: "Write", file_path: "/r/specs/a.md", content: "x" } as const;
const done = { exitCode: 0, stdout: "", stderr: "", isStdoutTruncated: false, isStderrTruncated: false };

async function started(fails: boolean, isError: boolean, $: Parameters<TestBody>[0], on: Parameters<TestBody>[1]) {
  const ran: string[] = [];
  on("tool.call", () => (isError ? { result: "no", isError: true } : { result: "ok" }));
  on("session.info", () => ({ value: { platform: "macos" } }) as never);
  on("process.run", (_, e) => {
    ran.push(e.argv.join(" "));
    return { value: { ...done, exitCode: fails ? 1 : 0 } };
  });
  const result = await $.tool.call(write);
  for (let i = 0; i < 50; i += 1) await Promise.resolve();
  return { ran, result };
}

test("a written spec is opened once", async ($, on) => {
  const { ran } = await started(false, false, $, on);
  expect(ran).toEqual(["open -a Typora /r/specs/a.md"]);
});
test("without Typora, the default app opens it", async ($, on) => {
  const { ran, result } = await started(true, false, $, on);
  expect(ran).toEqual(["open -a Typora /r/specs/a.md", "open /r/specs/a.md"]);
  expect(result.deny).toBeUndefined();
});
test("a failed edit opens nothing", async ($, on) => {
  const { ran } = await started(false, true, $, on);
  expect(ran).toEqual([]);
});
