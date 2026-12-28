import type { Register } from "claude-code";
import { opensWindow } from "./windows.ts";

const RUN = "Run it";
// The first answer is the one a stray Enter picks.
const ANSWERS = ["Don't run it", RUN];
const REFUSED = "The user isn't ready for a window to open. Ask before trying again.";

export const register: Register = (on, options) => {
  const pattern = String(options.skip ?? "");
  let skip: RegExp | undefined;
  let problem = "";
  try {
    skip = pattern === "" ? undefined : new RegExp(pattern);
  } catch (error) {
    problem = `The skip option isn't a valid regular expression, so it's ignored: ${String(error)}`;
  }

  on("tool.call", { tool: ["Bash", "PowerShell", "Monitor"] }, async ($, e, next) => {
    if (problem !== "") $.ui.toast(problem);
    problem = "";
    const command = e.command ?? "";
    if (!opensWindow(command, e.tool === "PowerShell" ? "powershell" : "bash") || skip?.test(command)) return next(e);
    const shown = command.length > 400 ? `${command.slice(0, 400)} …` : command;
    let answer = "";
    try {
      answer = await $.ui.ask(`This opens a window. Stop typing before you let it run.\n\n${shown}`, ANSWERS);
    } catch {
      // Dismissed, or nobody is there to ask.
    }
    return answer === RUN ? next(e) : { deny: REFUSED };
  }).catch((_, e, next) => (next.called ? next(e) : { deny: REFUSED }));
};
