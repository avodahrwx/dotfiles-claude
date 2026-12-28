import type { Register } from "claude-code";
import { check } from "./guard.ts";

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
    let branch: string | undefined;
    if (/\bpush\b/.test(command)) {
      try {
        branch = (await $.process.run(["git", "branch", "--show-current"], { timeoutMs: 5000 })).stdout.trim();
      } catch {
        // Without Git or a repository there's no current branch.
      }
    }
    const found = check(command, e.tool === "PowerShell" ? "powershell" : "bash", { branch, extra, off });
    return found ? { deny: `${found.reason} (${$.plugin.name}: ${found.rule})` } : next(e);
  });
};
