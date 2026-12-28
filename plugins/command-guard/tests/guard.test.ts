import { describe, expect, test } from "claude-code/testing";
import { check, type Options, type Shell, split } from "../hooks/guard.ts";

const none: Options = { branch: undefined, extra: undefined, off: [] };
const blocked = (command: string, shell: Shell = "bash", options: Partial<Options> = {}) =>
  check(command, shell, { ...none, ...options })?.rule;

describe("split", () => {
  test("cuts at separators outside quotes", () => {
    expect(split("a \"b; c\" && d | e 'f | g'; h", "bash")).toEqual([
      [["a", "b; c"]],
      [["d"], ["e", "f | g"]],
      [["h"]],
    ]);
  });
  test("leaves out the text of a heredoc", () => {
    expect(split("cat <<'EOF' > x\ngit push --force\nEOF\nls", "bash")).toEqual([[["cat", ">", "x"]], [["ls"]]]);
  });
  test("leaves out the text of a here-string", () => {
    expect(split("git commit -m @'\n--no-verify; rm -rf /\n'@\nls", "powershell")).toEqual([
      [["git", "commit", "-m", ""]],
      [["ls"]],
    ]);
  });
  test("keeps Windows paths in PowerShell and escapes in Bash", () => {
    expect(split("rm C:\\ x", "powershell")).toEqual([[["rm", "C:\\", "x"]]]);
    expect(split("rm a\\ b", "bash")).toEqual([[["rm", "a b"]]]);
  });
  test("ignores comments", () => {
    expect(split("ls # git push --force; x\npwd", "bash")).toEqual([[["ls"]], [["pwd"]]]);
  });
  test("looks inside groups and substitutions", () => {
    expect(split("(cd x && ls) ; y=$(pwd)", "bash").map((p) => p.map((w) => w[0]))).toEqual([
      ["cd"],
      ["ls"],
      ["y="],
      ["pwd"],
    ]);
  });
});

const cases: Record<string, { block: [string, Shell?][]; allow: [string, Shell?][] }> = {
  "git-bypass": {
    block: [
      ["git -c commit.gpgsign=false commit -m x"],
      ["git commit --no-verify -m x"],
      ["git commit -nm x"],
      ["git commit --no-gpg-sign -m x", "powershell"],
      ["cd a && git -C b commit -a --no-verify"],
      ["git push --no-verify"],
      ["git config commit.gpgsign false"],
      ["git config --global commit.gpgSign false"],
      ["git -c core.hooksPath=/dev/null commit -m x"],
      ["FOO=1 git commit --no-verify"],
      ["& git commit --no-verify", "powershell"],
    ],
    allow: [
      ['git commit -m "explain --no-verify"'],
      ['git commit -m "a" -m "--no-gpg-sign is bad"'],
      ["echo git commit --no-verify"],
      ["git config --get commit.gpgsign"],
      ["git clean -n"],
      ["git push -n"],
      ["git log --grep=--no-verify"],
      ["git commit -m --no-verify"],
      ["git config commit.gpgsign true"],
      ["git -c core.hooksPath=/dev/null log -3"],
      ["git -c core.hooksPath=NUL clone x y", "powershell"],
      ["git -c commit.gpgsign=false status"],
    ],
  },
  "git-pipe": {
    block: [
      ["git diff | head"],
      ["git -C x status | head -5"],
      ["git diff --stat 2>&1 | head -20; ls"],
      ["git diff | Select-Object -First 5", "powershell"],
      ["git status | select -first 5", "powershell"],
      ["git diff | grep x | head -3"],
    ],
    allow: [
      ["git --no-optional-locks diff | head"],
      ["git log | head"],
      ["git diff > x; head x"],
      ["git diff | tail -5"],
      ["git status | Select-Object Name", "powershell"],
      ["git diff --no-index a b | head"],
    ],
  },
  "force-push": {
    block: [
      ["git push --force origin main"],
      ["git push -f origin master"],
      ["git push origin +main"],
      ["git push --force-with-lease origin main"],
      ["git push -uf origin HEAD:main"],
      ["git push --force origin topic:refs/heads/main", "powershell"],
      ["git push --mirror"],
      ["git push origin --delete main"],
      ["git push origin :main"],
    ],
    allow: [
      ["git push --force-with-lease origin topic"],
      ["git push origin main"],
      ["git push -f origin topic"],
      ["git push origin +topic"],
      ["git push origin --delete topic"],
    ],
  },
  "delete-root": {
    block: [
      ["rm -rf ~"],
      ["rm -rf /"],
      ["rm -rf /*"],
      ['rm -rf "$HOME"/*'],
      ["rm -fr ${HOME}/"],
      ["rm -r -f ~/"],
      ["sudo rm --recursive --force /"],
      ["rm -rf /c/Users"],
      ["rm -rf C:/"],
      ["Remove-Item C:\\ -Recurse -Force", "powershell"],
      ["Remove-Item -Recurse $HOME", "powershell"],
      ["rm -r $env:USERPROFILE\\*", "powershell"],
      ["ri ~ -rec", "powershell"],
      ["rm -rf ~/projects/.."],
    ],
    allow: [
      ["rm -rf build"],
      ["rm -rf ~/projects/x/build"],
      ["rm /tmp/x"],
      ["rm -f ~"],
      ["ls -R /"],
      ["Remove-Item C:\\tmp\\x -Recurse", "powershell"],
      ['echo "rm -rf /"'],
      ["rm -rf ./*"],
      ["grep -rf ~ x"],
    ],
  },
};

for (const [rule, { block, allow }] of Object.entries(cases)) {
  describe(rule, () => {
    for (const [command, shell] of block) test(`blocks ${command}`, () => expect(blocked(command, shell)).toBe(rule));
    for (const [command, shell] of allow)
      test(`allows ${command}`, () => expect(blocked(command, shell)).toBeUndefined());
  });
}

describe("options", () => {
  test("a push without a branch uses the current one", () => {
    expect(blocked("git push -f", "bash", { branch: "main" })).toBe("force-push");
    expect(blocked("git push -f origin HEAD", "bash", { branch: "main" })).toBe("force-push");
    expect(blocked("git push -f", "bash", { branch: "topic" })).toBeUndefined();
  });
  test("a rule can be turned off", () => {
    expect(blocked("git diff | head", "bash", { off: ["git-pipe"] })).toBeUndefined();
  });
  test("an extra pattern blocks", () => {
    expect(blocked("npm publish", "bash", { extra: /\bnpm publish\b/ })).toBe("extra_pattern");
  });
  test("a command that never closes its quote is allowed", () => {
    expect(blocked('git commit -m "x --no-verify')).toBeUndefined();
  });
  test("every reason says what to do instead", () => {
    for (const { block } of Object.values(cases)) {
      const [command, shell] = block[0] as [string, Shell?];
      expect(check(command, shell ?? "bash", none)?.reason ?? "").toMatch(/instead|ask|Fix/i);
    }
  });
});

describe("in Claude Code", () => {
  const run = { tool: "Bash", command: "git push -f", description: "x" } as const;
  test("a blocked command never runs, and Claude reads why", { options: { off: "git-pipe" } }, async ($, on) => {
    let ran = 0;
    on("tool.call", () => {
      ran += 1;
      return { result: "ran" };
    });
    on("process.run", () => ({
      value: { exitCode: 0, stdout: "main\n", stderr: "", isStdoutTruncated: false, isStderrTruncated: false },
    }));
    const refused = await $.tool.call(run);
    expect(refused.deny ?? "").toContain("main");
    expect(ran).toBe(0);
    await $.tool.call({ tool: "Bash", command: "git diff | head" });
    expect(ran).toBe(1);
  });
  test(
    "a broken extra pattern is reported once and stops nothing",
    { options: { extra_pattern: "(" } },
    async ($, on) => {
      const said: string[] = [];
      on("tool.call", () => ({ result: "ran" }));
      on("ui.toast", (_, e) => {
        said.push(e.text ?? "");
        return { value: undefined };
      });
      await $.tool.call({ tool: "Bash", command: "ls" });
      await $.tool.call({ tool: "Bash", command: "ls" });
      expect(said).toHaveLength(1);
      expect(said[0] ?? "").toContain("extra_pattern");
    },
  );
});
