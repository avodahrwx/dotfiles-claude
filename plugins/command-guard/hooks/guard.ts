/** Decides whether a shell command should be stopped. */
import { type Shell, split } from "./split.ts";

export { type Shell, split } from "./split.ts";

export type Options = {
  /** The current branch, for a push that doesn't name one. */
  branch: string | undefined;
  extra: RegExp | undefined;
  off: readonly string[];
};

export type Finding = { rule: string; reason: string };

type Git = { command: string; args: string[]; config: string[]; locks: boolean };

const MAIN = new Set(["main", "master"]);
const PREFIXES = new Set(["sudo", "command", "env", "time", "exec", "nohup", "then", "do", "else", "if", "while", "!"]);
const FALSE = /^(false|no|off|0|)$/i;
const REASONS = {
  "git-bypass":
    "This skips commit signing or Git hooks. Fix what makes them fail, or ask the user to do it, for example to unlock their signing key.",
  "git-pipe":
    "A closed pipe can stop Git early and leave a stale index.lock. Write the output to a file, or use `git --no-optional-locks` instead.",
  "force-push":
    "This rewrites or deletes the main branch on the server. Push a new branch instead, or ask the user to do it.",
  "delete-root": "This deletes a home folder or a whole drive. Name the exact folder instead, or ask the user.",
} as const;

type Rule = keyof typeof REASONS;

export function check(command: string, shell: Shell, options: Options): Finding | undefined {
  if (options.extra?.test(command)) {
    return {
      rule: "extra_pattern",
      reason: "This matches the user's own pattern for commands to stop. Ask the user before trying another way.",
    };
  }
  for (const pipeline of split(command, shell)) {
    const parts = pipeline.map(withoutPrefix);
    const found = findRule(parts, shell, options);
    if (found) return { rule: found, reason: REASONS[found] };
  }
  return undefined;
}

function findRule(parts: string[][], shell: Shell, options: Options): Rule | undefined {
  const isOn = (rule: Rule) => !options.off.includes(rule);
  for (const [i, words] of parts.entries()) {
    const git = readGit(words);
    if (git && isOn("git-bypass") && skipsChecks(git)) return "git-bypass";
    if (git && isOn("git-pipe") && takesLock(git) && parts.slice(i + 1).some(stopsEarly)) return "git-pipe";
    if (git?.command === "push" && isOn("force-push") && rewritesMain(git.args, options.branch)) return "force-push";
    if (isOn("delete-root") && deletesRoot(words, shell)) return "delete-root";
  }
  return undefined;
}

/** Drops `FOO=1`, `sudo` and other words in front of the program. */
function withoutPrefix(words: string[]): string[] {
  const start = words.findIndex((w) => !(PREFIXES.has(w) || /^\w+=/.test(w)));
  return start < 0 ? [] : words.slice(start);
}

function program(words: string[]): string {
  return (words[0] ?? "")
    .replace(/^.*[\\/]/, "")
    .replace(/\.exe$/i, "")
    .toLowerCase();
}

function readGit(words: string[]): Git | undefined {
  if (program(words) !== "git") return undefined;
  const git: Git = { command: "", args: [], config: [], locks: true };
  for (let i = 1; i < words.length; i += 1) {
    const word = words[i] ?? "";
    if (word === "-c") git.config.push(words[i + 1] ?? "");
    if (/^(-c|-C|--git-dir|--work-tree|--namespace)$/.test(word)) i += 1;
    else if (word === "--no-optional-locks") git.locks = false;
    else if (!word.startsWith("-")) return { ...git, command: word, args: words.slice(i + 1) };
  }
  return git;
}

/** Returns the options and the other words. `values` are the letters whose option takes a value. */
function readOptions(args: string[], values: string, longValues: RegExp): { flags: string[]; rest: string[] } {
  const flags: string[] = [];
  const rest: string[] = [];
  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i] ?? "";
    if (arg === "--") return { flags, rest: [...rest, ...args.slice(i + 1)] };
    if (arg.startsWith("--")) {
      flags.push(arg);
      if (longValues.test(arg)) i += 1;
    } else if (arg.length > 1 && arg.startsWith("-")) {
      const letters = arg.slice(1);
      const value = [...letters].findIndex((c) => values.includes(c));
      flags.push(...[...(value < 0 ? letters : letters.slice(0, value))].map((c) => `-${c}`));
      if (value === letters.length - 1) i += 1;
    } else {
      rest.push(arg);
    }
  }
  return { flags, rest };
}

function skipsChecks(git: Git): boolean {
  const isOff = (setting: string) => {
    const [key = "", value = "true"] = setting.split(/=(.*)/s);
    return /^(commit|tag)\.gpgsign$/i.test(key) ? FALSE.test(value) : /^core\.hookspath$/i.test(key);
  };
  if (git.command === "config") {
    return git.args.some((arg, i) => /^(commit|tag)\.gpgsign$/i.test(arg) && FALSE.test(git.args[i + 1] ?? "true"));
  }
  if (!/^(commit|push|merge|rebase|am|cherry-pick|revert|pull|tag)$/.test(git.command)) return false;
  if (git.config.some(isOff)) return true;
  const isCommit = git.command === "commit";
  const long = /^--(message|file|author|date|template|reuse-message|reedit-message|fixup|squash|trailer|push-option)$/;
  const { flags } = readOptions(git.args, isCommit ? "mFCctSu" : "mFCosX", long);
  return flags.some((f) => f === "--no-verify" || f === "--no-gpg-sign" || (isCommit && f === "-n"));
}

function takesLock(git: Git): boolean {
  return git.locks && (git.command === "status" || (git.command === "diff" && !git.args.includes("--no-index")));
}

function stopsEarly(words: string[]): boolean {
  const name = program(words);
  return name === "head" || (/^select(-object)?$/.test(name) && words.some((w) => /^-f(i(r(s(t)?)?)?)?$/i.test(w)));
}

function rewritesMain(args: string[], branch: string | undefined): boolean {
  const { flags, rest } = readOptions(args, "o", /^--(push-option|repo|receive-pack|exec)$/);
  const has = (pattern: RegExp) => flags.some((f) => pattern.test(f));
  const forces = has(/^(-f|--force|--force-with-lease(=.*)?)$/);
  const deletes = has(/^(-d|--delete)$/);
  if (flags.includes("--mirror") || (forces && flags.includes("--all"))) return true;
  const refs = rest.slice(1);
  if (refs.length === 0) return forces && MAIN.has(branch ?? "");
  return refs.some((ref) => {
    const [source = "", target = source] = ref.replace(/^\+/, "").split(":");
    const name = target === "HEAD" || target === "@" ? (branch ?? "") : target.replace(/^refs\/heads\//, "");
    return MAIN.has(name) && (forces || deletes || ref.startsWith("+") || (source === "" && ref.startsWith(":")));
  });
}

function deletesRoot(words: string[], shell: Shell): boolean {
  const name = program(words);
  const isDelete = name === "rm" || (shell === "powershell" && /^(remove-item|ri|del|erase|rd|rmdir)$/.test(name));
  if (!isDelete) return false;
  const recursive =
    shell === "powershell" ? /^-r(e(c(u(r(s(e)?)?)?)?)?)?$|^-(rf|fr)$/i : /^-[a-z]*r[a-z]*$|^--recursive$/i;
  return words.some((w) => recursive.test(w)) && words.slice(1).some((w) => !w.startsWith("-") && isRoot(w));
}

function isRoot(word: string): boolean {
  const path = word
    .replaceAll("\\", "/")
    .replace(/^(\$HOME|\$\{HOME\}|\$env:(USERPROFILE|HOME)|\$\{env:(USERPROFILE|HOME)\}|%USERPROFILE%)(?=\/|$)/i, "~");
  const isAbsolute = path.startsWith("/");
  const parts: string[] = [];
  for (const part of path.split("/")) {
    if (part === ".." && parts.length === 0) return isAbsolute;
    if (part === "..") parts.pop();
    else if (part !== "" && part !== "." && part !== "*") parts.push(part);
  }
  const [first, ...others] = parts;
  if (first === undefined) return isAbsolute || path.startsWith("~");
  if (first === "~") return others.length === 0;
  // A drive, as Windows (`C:`) or Git Bash (`/c`) writes it.
  const isDrive = /^[a-z]:$/i.test(first) || (isAbsolute && /^[a-z]$/i.test(first));
  const [top, ...below] = isDrive ? others : parts;
  if (top === undefined) return true;
  return (isDrive || isAbsolute) && /^(users|home)$/i.test(top) && below.length <= 1;
}
