import type { Register } from "claude-code";
import { check, pushFolders } from "./guard.ts";

export const register: Register = (on, options) => {
  const text = (key: string) => String(options[key] ?? "");
  const off = text("off").split(/[\s,]+/);
  const pattern = text("extra_pattern");
  let extra: RegExp | undefined;
  let problem = "";
  try {
    extra = pattern === "" ? undefined : new RegExp(pattern);
  } catch (error) {
    problem = `extra_pattern isn't a valid regular expression, so it's ignored: ${String(error)}`;
  }

  on("tool.call", { tool: ["Bash", "PowerShell", "Monitor"] }, async ($, e, next) => {
    if (problem !== "") $.ui.toast(problem);
    problem = "";
    const command = e.command ?? "";
    const shell = e.tool === "PowerShell" ? "powershell" : "bash";
    const branches = new Map<string, string>();
    for (const folder of pushFolders(command, shell)) {
      try {
        const done = await $.process.run(askBranch(folder), { timeoutMs: 5000 });
        if (done.exitCode === 0) branches.set(folder, done.stdout.trim());
      } catch {
        // Without Git or a repository there's no current branch.
      }
    }
    const found = check(command, shell, { branches, extra, off });
    return found ? { deny: `${found.reason} (${$.plugin.name}: ${found.rule})` } : next(e);
  });
};

function askBranch(folder: string): string[] {
  const ask = ["branch", "--show-current"];
  if (folder === "") return ["git", ...ask];
  // Only a shell knows the home folder, and Git has one.
  const home = /^~(?:[\\/](.*))?$/s.exec(folder);
  if (home) return ["git", "-c", `alias.ask=!f() { cd "$HOME/$1" && git ${ask.join(" ")}; }; f`, "ask", home[1] ?? ""];
  // Git Bash writes C:/ as /c/, which Git itself doesn't understand.
  return ["git", "-C", folder.replace(/^\/([a-z])(?=\/|$)/i, "$1:"), ...ask];
}
