/** Decides whether a shell command should be stopped. */
import { type Command, commands, program, type Shell } from "./shell.ts";

export type Options = {
  /** The current branch of each folder that `pushFolders` returned. */
  branches: ReadonlyMap<string, string>;
  extra: RegExp | undefined;
  off: readonly string[];
};

export type Finding = { rule: string; reason: string };

type Git = { command: string; args: string[]; config: string[]; folder: string; locks: boolean };

const MAIN = new Set(["main", "master"]);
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
  for (const { parts, shell: inner, folder, switched, isCertain } of trace(command, shell)) {
    const actual = isNetwork(folder) ? "main" : (options.branches.get(folder) ?? "");
    const branches = isCertain ? switched : [...switched, actual];
    const found = findRule(parts, inner, options.off, branches);
    if (found) return { rule: found, reason: REASONS[found] };
  }
  return undefined;
}

/** Returns the folders whose branch matters. An empty one is the folder the command starts in. */
export function pushFolders(command: string, shell: Shell): string[] {
  const pushes = trace(command, shell).filter(({ parts }) => parts.some((w) => readGit(w)?.command === "push"));
  return [...new Set(pushes.map(({ folder }) => folder))].filter((folder) => !isNetwork(folder));
}

/** Windows sends the user's sign-in to the server when anything opens such a folder. */
function isNetwork(folder: string): boolean {
  return /^[\\/]{2}/.test(folder);
}

/** The folder a command runs in, and the branches that earlier commands may have switched to. */
type Place = { folder: string; switched: string[]; isCertain: boolean };

function trace(command: string, shell: Shell): (Command & Place)[] {
  // With nothing but `&&` between the commands, a push only runs if the switch before it worked.
  const stops = !/[;\n|]|(^|[^&>])&(?![&>])/.test(command);
  let current = "";
  // Two names can mean the same folder, so a switch counts for every folder.
  let switched: string[] = [];
  let isCertain = false;
  return commands(command, shell).map((c) => {
    const words = c.parts[0] ?? [];
    if (/^(cd|chdir|pushd|sl|set-location|push-location)$/.test(program(words))) {
      current = join(current, words.slice(1).find((w) => !w.startsWith("-")) ?? "~");
      isCertain = false;
    }
    const git = readGit(words);
    const folder = git?.folder ? join(current, git.folder) : current;
    const name = git && /^(switch|checkout)$/.test(git.command) ? chosenBranch(git.args) : undefined;
    if (git && name !== undefined) {
      // `git checkout x` may also restore a file, and `-` is whatever branch came before.
      const isBranch = (git.command === "switch" || git.args.length > 1) && /^[^-@]/.test(name);
      isCertain = stops && isBranch && git.folder === "";
      switched = isCertain ? [name] : [...switched, name];
    }
    return { ...c, folder, switched, isCertain: isCertain && folder === current };
  });
}

function join(folder: string, next: string): string {
  return folder === "" || /^([\\/~]|[a-z]:)/i.test(next) ? next : `${folder.replace(/[\\/]+$/, "")}/${next}`;
}

function chosenBranch(args: string[]): string | undefined {
  const created = args.findIndex((a) => /^(-[bBcC]|--(force-)?create|--orphan)$/.test(a));
  if (created >= 0) return args[created + 1];
  // `git checkout main file` and `git checkout -- file` change files.
  return args.length === 1 ? args[0] : undefined;
}

function findRule(
  parts: string[][],
  shell: Shell,
  off: readonly string[],
  branches: readonly string[],
): Rule | undefined {
  const isOn = (rule: Rule) => !off.includes(rule);
  for (const [i, words] of parts.entries()) {
    const git = readGit(words);
    if (git && isOn("git-bypass") && skipsChecks(git)) return "git-bypass";
    if (git && isOn("git-pipe") && takesLock(git) && parts.slice(i + 1).some(stopsEarly)) return "git-pipe";
    if (git?.command === "push" && isOn("force-push") && rewritesMain(git.args, branches)) return "force-push";
    if (isOn("delete-root") && deletesRoot(words, shell)) return "delete-root";
  }
  return undefined;
}

function readGit(words: string[]): Git | undefined {
  if (program(words) !== "git") return undefined;
  const git: Git = { command: "", args: [], config: [], folder: "", locks: true };
  for (let i = 1; i < words.length; i += 1) {
    const word = words[i] ?? "";
    if (word === "-c") git.config.push(words[i + 1] ?? "");
    if (word === "-C") git.folder = join(git.folder, words[i + 1] ?? "");
    if (/^(-c|-C|--git-dir|--work-tree|--namespace)$/.test(word)) i += 1;
    else if (word === "--no-optional-locks") git.locks = false;
    else if (!word.startsWith("-")) return { ...git, command: word, args: words.slice(i + 1) };
  }
  return git;
}

/**
 * Returns the options and the other words. `values` are the letters whose option takes a value, and `attached` the ones
 * whose value can only be in the same word.
 */
function readOptions(
  args: string[],
  values: string,
  longValues: RegExp,
  attached = "",
): { flags: string[]; rest: string[] } {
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
      const value = [...letters].findIndex((c) => (values + attached).includes(c));
      flags.push(...[...(value < 0 ? letters : letters.slice(0, value))].map((c) => `-${c}`));
      if (value === letters.length - 1 && values.includes(letters.slice(-1))) i += 1;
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
    return git.args.some((arg, i) => {
      const value = git.args[i + 1] ?? "true";
      // A project's own hooks folder is fine. One that can't hold hooks turns them off.
      if (/^core\.hookspath$/i.test(arg)) return /^(\/dev\/null|nul|)$/i.test(value);
      return /^(commit|tag)\.gpgsign$/i.test(arg) && FALSE.test(value);
    });
  }
  if (!/^(commit|push|merge|rebase|am|cherry-pick|revert|pull|tag)$/.test(git.command)) return false;
  if (git.config.some(isOff)) return true;
  const isCommit = git.command === "commit";
  const long = /^--(message|file|author|date|template|reuse-message|reedit-message|fixup|squash|trailer|push-option)$/;
  const { flags } = readOptions(git.args, isCommit ? "mFCct" : "mFosX", long, isCommit ? "Su" : "SC");
  return flags.some((f) => /^--no-(veri(f|fy)?|g(p(g(-(s(i(gn?)?)?)?)?)?)?)$/.test(f) || (isCommit && f === "-n"));
}

function takesLock(git: Git): boolean {
  return git.locks && (git.command === "status" || (git.command === "diff" && !git.args.includes("--no-index")));
}

function stopsEarly(words: string[]): boolean {
  const name = program(words);
  return name === "head" || (/^select(-object)?$/.test(name) && words.some((w) => /^-f(i(r(s(t)?)?)?)?$/i.test(w)));
}

function rewritesMain(args: string[], branches: readonly string[]): boolean {
  const { flags, rest } = readOptions(args, "o", /^--(push-option|repo|receive-pack|exec)$/);
  const has = (pattern: RegExp) => flags.some((f) => pattern.test(f));
  const forces = has(/^(-f|--force|--force-with-lease(=.*)?)$/);
  const deletes = has(/^(-d|--delete)$/);
  if (flags.includes("--mirror") || (forces && flags.includes("--all"))) return true;
  const refs = rest.slice(1);
  if (refs.length === 0) return forces && branches.some((b) => MAIN.has(b));
  return refs.some((ref) => {
    const [source = "", target = source] = ref.replace(/^\+/, "").split(":");
    const names = target === "HEAD" || target === "@" ? branches : [target.replace(/^refs\/heads\//, "")];
    return (
      names.some((n) => MAIN.has(n)) &&
      (forces || deletes || ref.startsWith("+") || (source === "" && ref.startsWith(":")))
    );
  });
}

function deletesRoot(words: string[], shell: Shell): boolean {
  const name = program(words);
  const isDelete = name === "rm" || (shell === "powershell" && /^(remove-item|ri|del|erase|rd|rmdir)$/.test(name));
  if (!isDelete) return false;
  const recursive =
    shell === "powershell" ? /^-r(e(c(u(r(s(e)?)?)?)?)?)?(:\$true)?$|^-(rf|fr)$/i : /^-[a-z]*r[a-z]*$|^--recursive$/i;
  const targets = words.slice(1).flatMap((w) => (shell === "powershell" ? w.split(",") : [w]));
  return words.some((w) => recursive.test(w)) && targets.some((w) => !w.startsWith("-") && isRoot(w));
}

function isRoot(word: string): boolean {
  const path = word
    .replaceAll("\\", "/")
    .replace(/^(\$HOME|\$\{HOME\}|\$env:(USERPROFILE|HOME)|\$\{env:(USERPROFILE|HOME)\}|%USERPROFILE%)(?=\/|$)/i, "~")
    // WSL has the drives here.
    .replace(/^\/mnt(?=\/[a-z](\/|$))/i, "")
    .replace(/(\/\*?)+$/, (end) => (end.length === word.length ? "/" : ""));
  const isAbsolute = path.startsWith("/");
  const parts: string[] = [];
  for (const part of path.split("/")) {
    if (part === ".." && parts.length === 0) return isAbsolute;
    if (part === "..") parts.pop();
    else if (part !== "" && part !== ".") parts.push(part);
  }
  const [first, ...others] = parts;
  if (first === undefined) return isAbsolute || path.startsWith("~");
  if (first === "~") return others.length === 0;
  // A drive, as Windows (`C:`) or Git Bash (`/c`) writes it.
  const isDrive = /^[a-z]:$/i.test(first) || (isAbsolute && /^[a-z]$/i.test(first));
  const [top, ...below] = isDrive ? others : parts;
  if (top === undefined) return true;
  if (isAbsolute && top === "root" && below.length === 0) return true;
  return (isDrive || isAbsolute) && /^(users|home)$/i.test(top) && below.length <= 1;
}
