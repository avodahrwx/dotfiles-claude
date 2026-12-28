import type { EngineInterface, Register } from "claude-code";
import { isDoc, openers } from "./preview.ts";

export const register: Register = (on, options) => {
  const program = String(options.program ?? "").trim();

  on("tool.call", { tool: ["Write", "Edit"] }, async ($, e, next) => {
    const result = await next(e);
    if (isDoc(e.file_path) && result.deny === undefined && result.isError !== true) {
      // Claude doesn't wait for the app, and a missing app is no reason to bother anyone.
      open($, e.file_path, program).catch(() => undefined);
    }
    return result;
  });
};

async function open($: EngineInterface, file: string, program: string): Promise<void> {
  const { platform = "unknown" } = await $.session.info();
  for (const { argv, env } of openers(file, platform, program)) {
    try {
      const done = await $.process.run(argv, env ? { env } : {});
      if (done.exitCode === 0) return;
    } catch {
      // This one can't start. Try the next.
    }
  }
}
