/**
 * Splits a shell command into the commands that would run, without running anything.
 *
 * Plugins can't share files, so command-guard and window-guard each have a copy. A check in this repository keeps
 * them the same.
 */

export type Shell = "bash" | "powershell";

/** A pipeline. Each part is a list of words, starting with the program. */
export type Command = { parts: string[][]; shell: Shell };

/** What a word holds in place of a command whose output isn't known. */
const OUTPUT = "$()";
const HEREDOC = /^<<(-?)[ \t]*(?:(['"])(.+?)\2|\\?([\w.-]+))/;
const SPACE = /\s/;
// Stand for `<` and `>` outside quotes, so that a quoted one isn't taken for a redirect.
const IN = "\uE000";
const OUT = "\uE001";
const REDIRECT = /^(\d*|&|\*)(\uE001\uE001?|\uE000{1,3})/;
const MAX_DEPTH = 5;

class Splitter {
  private readonly pipelines: string[][][] = [];
  private pipeline: string[][] = [];
  private words: string[] = [];
  private word: string | undefined;
  private heredocs: { end: string; tabs: boolean }[] = [];
  private groups = 0;
  private at = 0;
  private readonly isPowerShell: boolean;

  private readonly text: string;

  constructor(text: string, shell: Shell) {
    this.text = text.replaceAll(/[\uE000\uE001]/g, "?");
    this.isPowerShell = shell === "powershell";
  }

  /** If a quote is never closed, returns what came before it. */
  run(): string[][][] {
    while (this.at < this.text.length) {
      if (!this.step()) {
        this.word = undefined;
        break;
      }
    }
    this.endCommand();
    return this.pipelines;
  }

  /** Reads one thing. Returns false if something in it never ends. */
  private step(): boolean {
    const c = this.text.charAt(this.at);
    if (this.hereString()) return true;
    if (c === '"') return this.doubleQuoted();
    if (c === "'") return this.singleQuoted();
    if (c === "$" && !this.isPowerShell && this.startsWith("$'")) return this.escapedQuoted();
    if (this.startsWith("$(")) return this.substitution();
    if (c === "(" && this.isPowerShell) return this.nested(1, ")");
    if (c === "`" && !this.isPowerShell) return this.nested(1, "`");
    if (!this.special(c) && !this.operator(c)) this.plain(c);
    return true;
  }

  private plain(c: string): void {
    if (c !== "<" && c !== ">") {
      this.add(c);
      return;
    }
    // In `a>b` the word ends at the arrow. In `2>b` and `>>b` it doesn't.
    if (!/^(\d*|&|\*)[\uE000\uE001]*$/.test(this.word ?? "")) this.endWord();
    this.word = (this.word ?? "") + (c === "<" ? IN : OUT);
    this.at += 1;
  }

  private startsWith(text: string): boolean {
    return this.text.startsWith(text, this.at);
  }

  /** Handles what isn't text and isn't an operator either. */
  private special(c: string): boolean {
    if (c === (this.isPowerShell ? "`" : "\\")) {
      const next = this.text.charAt(this.at + 1);
      if (next !== "\n") this.word = (this.word ?? "") + next;
      this.at += 2;
      return true;
    }
    if (c === "#" && this.word === undefined) {
      this.skipTo("\n");
      return true;
    }
    if (this.isPowerShell && this.startsWith("<#")) {
      this.skipTo("#>", 2);
      return true;
    }
    if (this.startsWith("${")) {
      const end = this.text.indexOf("}", this.at);
      this.add(this.text.slice(this.at, end < 0 ? undefined : end + 1));
      return true;
    }
    if (c === "(" && this.word === undefined && this.startsWith("((")) {
      this.arithmetic(0);
      return true;
    }
    const heredoc =
      this.isPowerShell || this.startsWith("<<<") ? null : HEREDOC.exec(this.text.slice(this.at, this.at + 200));
    if (heredoc) {
      this.endWord();
      this.heredocs.push({ end: heredoc[3] ?? heredoc[4] ?? "", tabs: heredoc[1] === "-" });
      this.at += heredoc[0].length;
      return true;
    }
    return false;
  }

  private operator(c: string): boolean {
    const next = this.text.charAt(this.at + 1);
    if (c === "\n") {
      this.newline();
    } else if (SPACE.test(c)) {
      this.endWord();
      this.at += 1;
    } else if (c === "|") {
      this.endPart(next === "|");
      this.at += next === "|" || next === "&" ? 2 : 1;
    } else if (c === "&") {
      return this.ampersand(next);
    } else if (c === ";" || c === "(" || c === ")" || this.isBlockEdge(c, next)) {
      if (c === "(") this.groups += 1;
      if (c === ")") this.groups -= 1;
      this.endCommand();
      this.at += 1;
    } else {
      return false;
    }
    return true;
  }

  private ampersand(next: string): boolean {
    // `2>&1` and `&> file` send output somewhere. They don't end the command.
    if (next === ">") this.endWord();
    if (this.text.charAt(this.at - 1) === ">" || next === ">") return false;
    this.endCommand();
    this.at += next === "&" ? 2 : 1;
    return true;
  }

  private isBlockEdge(c: string, next: string): boolean {
    if (this.isPowerShell) return c === "{" || c === "}";
    return this.word === undefined && ((c === "{" && SPACE.test(next)) || c === "}");
  }

  private newline(): void {
    this.endWord();
    // A line that ends in a pipe goes on.
    if (this.words.length > 0) this.endCommand();
    this.at += 1;
    for (const { end, tabs } of this.heredocs) {
      while (this.at < this.text.length) {
        const stop = this.text.indexOf("\n", this.at);
        const line = this.text.slice(this.at, stop < 0 ? undefined : stop);
        this.at = stop < 0 ? this.text.length : stop + 1;
        if ((tabs ? line.replace(/^\t+/, "") : line).replace(/\r$/, "") === end) break;
      }
    }
    this.heredocs = [];
  }

  private hereString(): boolean {
    const start = this.isPowerShell ? /^@(['"])[ \t]*\r?\n/.exec(this.text.slice(this.at, this.at + 200)) : null;
    if (!start) return false;
    const end = this.text.indexOf(`\n${start[1]}@`, this.at + start[0].length - 1);
    this.word = this.word ?? "";
    this.at = end < 0 ? this.text.length : end + 3;
    return true;
  }

  private singleQuoted(): boolean {
    this.word = this.word ?? "";
    for (;;) {
      const end = this.text.indexOf("'", this.at + 1);
      if (end < 0) return false;
      this.word += this.text.slice(this.at + 1, end);
      this.at = end + 1;
      // PowerShell writes a quote inside quotes twice.
      if (!this.isPowerShell || this.text.charAt(this.at) !== "'") return true;
      this.word += "'";
    }
  }

  /** Bash's `$'…'`, where a backslash escapes a quote. */
  private escapedQuoted(): boolean {
    this.word = this.word ?? "";
    for (let i = this.at + 2; i < this.text.length; i += 1) {
      const c = this.text.charAt(i);
      if (c === "'") {
        this.at = i + 1;
        return true;
      }
      if (c === "\\") i += 1;
      this.word += this.text.charAt(i);
    }
    return false;
  }

  private doubleQuoted(): boolean {
    this.word = this.word ?? "";
    this.at += 1;
    while (this.at < this.text.length) {
      const c = this.text.charAt(this.at);
      const next = this.text.charAt(this.at + 1);
      if (c === '"' && !(this.isPowerShell && next === '"')) {
        this.at += 1;
        return true;
      }
      if (this.startsWith("$(")) {
        if (!this.substitution()) return false;
      } else if (c === "`" && !this.isPowerShell) {
        if (!this.nested(1, "`")) return false;
      } else {
        const isEscape = this.isPowerShell ? c === "`" || c === '"' : c === "\\" && /["\\$`\n]/.test(next);
        this.word += isEscape ? next : c;
        this.at += isEscape ? 2 : 1;
      }
    }
    return false;
  }

  private substitution(): boolean {
    if (!this.isPowerShell && this.startsWith("$((")) return this.arithmetic(1);
    return this.nested(2, ")");
  }

  /** Skips `((…))`. A shift in it looks like a heredoc. */
  private arithmetic(start: number): boolean {
    let depth = 0;
    for (let i = this.at + start; i < this.text.length; i += 1) {
      const c = this.text.charAt(i);
      if (c === "(") depth += 1;
      if (c === ")") depth -= 1;
      if (depth === 0) {
        this.word = (this.word ?? "") + OUTPUT;
        this.at = i + 1;
        return true;
      }
    }
    this.at = this.text.length;
    return false;
  }

  /** Reads the commands up to `close`, then goes on with the word they're part of. */
  private nested(skip: number, close: string): boolean {
    const { pipeline, words, word, heredocs, groups } = this;
    this.pipeline = [];
    this.words = [];
    this.word = undefined;
    this.heredocs = [];
    this.groups = 0;
    this.at += skip;
    let ends = false;
    while (this.at < this.text.length && !ends) {
      if (this.text.charAt(this.at) === close && this.groups === 0) {
        ends = true;
        this.at += 1;
      } else if (!this.step()) {
        this.word = undefined;
        break;
      }
    }
    this.endCommand();
    this.pipeline = pipeline;
    this.words = words;
    this.word = (word ?? "") + OUTPUT;
    this.heredocs = heredocs;
    this.groups = groups;
    return ends;
  }

  private skipTo(end: string, extra = 0): void {
    const found = this.text.indexOf(end, this.at);
    this.at = found < 0 ? this.text.length : found + extra;
  }

  private add(text: string): void {
    this.word = (this.word ?? "") + text;
    this.at += text.length;
  }

  private endWord(): void {
    if (this.word !== undefined) this.words.push(this.word);
    this.word = undefined;
  }

  private endPart(isLast: boolean): void {
    this.endWord();
    if (this.words.length > 0) this.pipeline.push(this.words);
    this.words = [];
    if (isLast) this.endCommand();
  }

  private endCommand(): void {
    this.endWord();
    if (this.words.length > 0) this.pipeline.push(this.words);
    this.words = [];
    if (this.pipeline.length > 0) this.pipelines.push(this.pipeline);
    this.pipeline = [];
  }
}

/** Returns every pipeline as it's written, the ones inside `$(…)` first. */
export function split(text: string, shell: Shell): string[][][] {
  return new Splitter(text, shell).run().map((pipeline) => pipeline.map((words) => words.map(withArrows)));
}

function withArrows(word: string): string {
  return word.replaceAll(IN, "<").replaceAll(OUT, ">");
}

/** Returns every pipeline that would run, without `sudo` and the like, and with what `bash -c "…"` runs. */
export function commands(text: string, shell: Shell, depth = 0): Command[] {
  return new Splitter(text, shell).run().flatMap((pipeline) => {
    const parts = pipeline.map((words) => withoutPrefix(withoutRedirects(words)));
    const inner = depth < MAX_DEPTH ? parts.map(innerCommand).filter((x) => x !== undefined) : [];
    return [{ parts, shell }, ...inner.flatMap((x) => commands(x.text, x.shell, depth + 1))];
  });
}

/** Returns the program's name, without its folder and `.exe`. */
export function program(words: string[]): string {
  return (words[0] ?? "")
    .replace(/^.*[\\/]/, "")
    .replace(/\.exe$/i, "")
    .toLowerCase();
}

function withoutRedirects(words: string[]): string[] {
  const kept: string[] = [];
  for (let i = 0; i < words.length; i += 1) {
    const word = words[i] ?? "";
    const arrow = REDIRECT.exec(word);
    if (!arrow) kept.push(withArrows(word));
    else if (arrow[0] === word) i += 1;
  }
  return kept;
}

/** Words that come before a command, with their options that take a value. */
const PREFIXES: Record<string, RegExp | undefined> = {
  sudo: /^(-[a-zA-Z]*[ugpCDhRrTtU]|--(user|group|prompt|chdir|host|role|type))$/,
  gsudo: /^(-[ui]|--(user|integrity|loglevel))$/,
  env: /^(-[a-z]*[uC]|--(unset|chdir))$/,
  timeout: /^(-[a-z]*[sk]|--(signal|kill-after))$/,
  nice: /^(-n|--adjustment)$/,
  exec: /^-a$/,
  xargs: /^-[a-zA-Z]*[IdEnLPsa]$/,
  wsl: /^(-[du]|--(distribution|user|cd|shell-type))$/,
  ...Object.fromEntries(
    ["command", "nohup", "time", "then", "do", "else", "if", "while", "until", "!", "return"].map((w) => [w, /^$/]),
  ),
};

function withoutPrefix(all: string[]): string[] {
  let words = all;
  for (;;) {
    const [first = "", second = ""] = words;
    const name = program(words);
    const attached = /^(?:\[[\w.]+\])?\$[\w:.]+\+?=(.+)$/s.exec(first);
    if (attached) {
      words = [attached[1] ?? "", ...words.slice(1)];
    } else if (/^(\[[\w.]+\])?\$[\w:.]+$/.test(first) && /^([-+*/]|\?\?)?=$/.test(second)) {
      words = words.slice(2);
    } else if (/^\w+\+?=/.test(first)) {
      words = words.slice(1);
    } else if (Object.hasOwn(PREFIXES, name)) {
      words = withoutOptions(words.slice(1), PREFIXES[name] ?? /^$/);
      if (name === "timeout") words = words.slice(1);
    } else {
      return words;
    }
  }
}

function withoutOptions(words: string[], takesValue: RegExp): string[] {
  let i = 0;
  while ((words[i] ?? "").startsWith("-")) {
    if (words[i] === "--") return words.slice(i + 1);
    i += takesValue.test(words[i] ?? "") ? 2 : 1;
  }
  return words.slice(i);
}

/** Returns the command inside `bash -c "…"`, `pwsh -Command …` or `cmd /c …`. */
function innerCommand(words: string[]): { text: string; shell: Shell } | undefined {
  const name = program(words);
  const args = words.slice(1);
  const after = (option: RegExp, stop: RegExp) => {
    const i = args.findIndex((a) => option.test(a) || stop.test(a));
    return i >= 0 && option.test(args[i] ?? "") ? args.slice(i + 1) : [];
  };
  if (/^(ba|z|da)?sh$/.test(name)) {
    const [text] = after(/^-[a-z]*c$/, /^[^-]/);
    return text === undefined ? undefined : { text, shell: "bash" };
  }
  let rest: string[] = [];
  if (/^(pwsh|powershell)$/.test(name)) rest = after(/^-c(o\w*)?$/i, /^-f(ile)?$/i);
  // `cmd` has no lexer of its own here. PowerShell's keeps its backslashes too.
  if (name === "cmd") rest = after(/^\/{1,2}[ck]$/i, /^[^/]/);
  return rest.length > 0 ? { text: rest.join(" "), shell: "powershell" } : undefined;
}
