import { describe, expect, test } from "claude-code/testing";
import { check, type Options, pushFolders } from "../hooks/guard.ts";
import { commands, type Shell, split } from "../hooks/shell.ts";

const none: Options = { branches: new Map(), extra: undefined, off: [] };
const blocked = (command: string, shell: Shell = "bash", options: Partial<Options> = {}) =>
  check(command, shell, { ...none, ...options })?.rule;
/** The way Claude writes a commit message. */
const commit = (message: string, options = "") => `git commit ${options}-m "$(cat <<'EOF'\n${message}\nEOF\n)"`;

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
      ["pwd"],
      ["y=$()"],
    ]);
  });
  test("reads a substitution inside double quotes as commands", () => {
    expect(split('a "b $(c "d e" | f) g" h', "bash")).toEqual([[["c", "d e"], ["f"]], [["a", "b $() g", "h"]]]);
    expect(split('a "$(b "c")" d', "powershell")).toEqual([[["b", "c"]], [["a", "$()", "d"]]]);
  });
  test("quotes in a commit message don't end it", () => {
    expect(split(`${commit('Say "don\'t" (or `x`)')} && ls`, "bash")).toEqual([
      [["cat"]],
      [["git", "commit", "-m", "$()"]],
      [["ls"]],
    ]);
  });
  test("a shift isn't a heredoc", () => {
    expect(split("echo $((1<<3))\nls", "bash").at(-1)).toEqual([["ls"]]);
  });
  test("reads quotes with escapes", () => {
    expect(split("a $'it\\'s; b' && c", "bash")).toEqual([[["a", "it's; b"]], [["c"]]]);
  });
  test("keeps what came before a quote that never closes", () => {
    expect(split("a && b 'c", "bash")).toEqual([[["a"]], [["b"]]]);
  });
});

describe("commands", () => {
  const programs = (command: string, shell: Shell = "bash") => commands(command, shell).map((c) => c.parts[0]?.[0]);
  for (const command of [
    "FOO=1 a x",
    "sudo -E -u someone a x",
    "env -u X Y=1 a x",
    "timeout -k 5 60 a x",
    "time nohup a x",
    "wsl -d U -- a x",
  ])
    test(command, () => expect(programs(command)).toEqual(["a"]));
  for (const command of ["$p = a x", "$p=a x", "& a x", "$env:X += a x", "[string]$p = a x", "return a x"])
    test(command, () => expect(programs(command, "powershell")).toEqual(["a"]));
  for (const command of ["bash -lc 'a x'", "pwsh -NoProfile -Command a x", "cmd.exe /s /c a x", "wsl -- bash -c 'a x'"])
    test(command, () => expect(programs(command).at(-1)).toBe("a"));
  test("a script file isn't read as a command", () => {
    expect(programs("pwsh -File x.ps1 -c a")).toEqual(["pwsh"]);
  });
  test("output sent to a file isn't an argument", () => {
    expect(commands("a b 2>&1 > c 2>/dev/null &>> d", "bash")[0]?.parts).toEqual([["a", "b"]]);
    expect(commands("a b>c >d>e", "bash")[0]?.parts).toEqual([["a", "b"]]);
    expect(commands("a b&>c", "bash")[0]?.parts).toEqual([["a", "b"]]);
    expect(commands("a b *> c", "powershell")[0]?.parts).toEqual([["a", "b"]]);
  });
  test("a quoted arrow is a word like any other", () => {
    expect(commands("a '>' b \">x\" \\> c", "bash")[0]?.parts).toEqual([["a", ">", "b", ">x", ">", "c"]]);
    expect(commands("a '>' b", "powershell")[0]?.parts).toEqual([["a", ">", "b"]]);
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
      [commit('Say "don\'t" to users', "--no-verify ")],
      ["git commit -S --no-verify -m x"],
      ["git commit -u -n -m x"],
      ["git commit --no-verif -m x"],
      ["git commit --no-gpg -m x"],
      ["git config core.hooksPath /dev/null"],
      ["git config --global core.hooksPath ''"],
      ["sudo -E git commit --no-verify"],
      ["timeout 60 git commit --no-verify"],
      ['x="$(git commit --no-verify -m x)"'],
      ["echo $((1<<3))\ngit commit --no-verify"],
      ["bash -c 'git commit --no-verify'"],
      ["$r = git commit --no-verify -m x", "powershell"],
      ["[void](git commit --no-verify)", "powershell"],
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
      [commit('Run "npm test -n 1" first')],
      [commit('Explain why "we use --no-verify never" here')],
      ["cat <<\\EOF > a.md\ngit commit --no-verify\nEOF"],
      ["git config core.hooksPath .githooks"],
      ["git config --get core.hooksPath"],
      ["git commit --no-verbose -m x"],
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
      ['out="$(git status | head -5)"'],
      ["git diff |\n head"],
      ["$out = git status | Select-Object -First 5", "powershell"],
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
      [`${commit('Say "don\'t"')} && git push --force origin main`],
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
      ["sudo -E rm -rf /"],
      ["sudo -u someone rm -rf /home/someone"],
      ["rm -rf /root"],
      ["rm -rf /mnt/c"],
      ["rm -rf '>' /"],
      ["rm -rf ~>log"],
      ["rm -rf /mnt/c/Users/me"],
      ["Remove-Item ~,C:\\x -Recurse", "powershell"],
      ["Remove-Item -Recurse:$true ~", "powershell"],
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
      ["rm -rf /home/*/x"],
      ["rm -rf /mnt/c/tmp"],
      ["Remove-Item -Recurse:$false ~", "powershell"],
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
  const onMain = { branches: new Map([["", "main"]]) };
  test("a push without a branch uses the current one", () => {
    for (const command of [
      "git push -f",
      "git push -f origin HEAD",
      "git push --force origin 2>&1",
      "git push -f > log",
    ])
      expect(blocked(command, "bash", onMain)).toBe("force-push");
    expect(blocked("$x = git push --force", "powershell", onMain)).toBe("force-push");
    expect(blocked("git push -f", "bash", { branches: new Map([["", "topic"]]) })).toBeUndefined();
  });
  test("a branch chosen in the same command counts", () => {
    expect(blocked("git switch -c fix && git push -f", "bash", onMain)).toBeUndefined();
    expect(blocked("git checkout main && git push -f")).toBe("force-push");
    expect(blocked("git checkout -- main && git push -f")).toBeUndefined();
  });
  test("a branch that may not have been chosen doesn't hide the real one", () => {
    const onMain = { branches: new Map([["", "main"]]) };
    for (const command of [
      "git checkout src && git push -f",
      "git switch fix; git push -f",
      "git switch -c fix; git push -f",
      "git switch - && git push -f",
      "git -C other switch fix && git push -f",
      "git switch -c fix | cat && git push -f",
      "git switch fix & git push -f",
      "git switch fix || git push -f",
    ])
      expect([command, blocked(command, "bash", onMain)]).toEqual([command, "force-push"]);
    expect(blocked("git switch fix && git push -f", "bash", onMain)).toBeUndefined();
    expect(blocked("git switch fix && git push -f 2>&1", "bash", onMain)).toBeUndefined();
    const onTopic = { branches: new Map([["", "topic"]]) };
    for (const command of [
      "git -C . switch main && git push -f",
      "git switch main && git -C . push -f",
      "git switch main; cd . && git push -f",
      "git switch main; git checkout x; git push -f",
    ])
      expect([command, blocked(command, "bash", onTopic)]).toEqual([command, "force-push"]);
    expect(blocked("git switch main && git pull && git switch topic && git push -f", "bash", onTopic)).toBeUndefined();
  });
  test("a network folder is never opened, and its branch counts as main", () => {
    for (const command of [
      "cd //host/share && git push -f",
      "git -C //host/share push -f",
      "git -C '\\\\host\\share' push -f",
      "cd //host/share && cd x && git push -f",
    ]) {
      expect([command, pushFolders(command, "bash")]).toEqual([command, []]);
      expect(blocked(command)).toBe("force-push");
    }
    expect(pushFolders("cd / && git -C x push -f", "bash")).toEqual(["/x"]);
  });
  test("the branch is the one in the folder of the push", () => {
    const there = {
      branches: new Map([
        ["../b", "main"],
        ["", "topic"],
        ["/x/y", "main"],
      ]),
    };
    expect(blocked("git -C ../b push -f", "bash", there)).toBe("force-push");
    expect(blocked("cd /x && cd y && git push -f", "bash", there)).toBe("force-push");
    expect(blocked("git -C ../b push -f", "bash", onMain)).toBeUndefined();
    expect(pushFolders("cd /x && git -C y push -f; git status", "bash")).toEqual(["/x/y"]);
    expect(pushFolders("git push -f", "bash")).toEqual([""]);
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
  test("asks Git about the folder of the push", async ($, on) => {
    const asked: string[] = [];
    on("tool.call", () => ({ result: "ran" }));
    on("process.run", (_, e) => {
      asked.push(e.argv.join(" "));
      return {
        value: { exitCode: 0, stdout: "main\n", stderr: "", isStdoutTruncated: false, isStderrTruncated: false },
      };
    });
    const refused = await $.tool.call({ tool: "Bash", command: "cd /c/x && git push -f" });
    expect(refused.deny ?? "").toContain("main");
    expect(asked).toEqual(["git -C c:/x branch --show-current"]);
    await $.tool.call({ tool: "Bash", command: "cd ~/x && git push -f" });
    expect(asked[1] ?? "").toContain("$HOME");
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
