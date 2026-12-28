/** Splits a shell command into the words that would run, without running anything. */

export type Shell = "bash" | "powershell";

/** Commands. Each one is a pipeline, and each part of a pipeline is a list of words. */
export type Commands = string[][][];

const HEREDOC = /^<<(-?)[ \t]*(['"]?)([\w.-]+)\2/;
const SPACE = /\s/;

class Splitter {
  private readonly commands: Commands = [];
  private pipeline: string[][] = [];
  private words: string[] = [];
  private word: string | undefined;
  private heredocs: { end: string; tabs: boolean }[] = [];
  private at = 0;

  constructor(
    private readonly text: string,
    private readonly shell: Shell,
  ) {}

  /** Returns no commands at all if a quote is never closed. */
  run(): Commands {
    while (this.at < this.text.length) if (!this.step()) return [];
    this.endCommand();
    return this.commands;
  }

  private step(): boolean {
    const c = this.text.charAt(this.at);
    if (this.hereString()) return true;
    if (c === '"' || c === "'") return this.quoted(c);
    if (this.special(c) || this.operator(c)) return true;
    this.add(c);
    return true;
  }

  /** Handles what isn't text and isn't an operator either. */
  private special(c: string): boolean {
    const powershell = this.shell === "powershell";
    if (c === (powershell ? "`" : "\\")) {
      const next = this.text.charAt(this.at + 1);
      if (next !== "\n") this.word = (this.word ?? "") + next;
      this.at += 2;
      return true;
    }
    if (c === "#" && this.word === undefined) {
      this.skipTo("\n");
      return true;
    }
    if (powershell && this.text.startsWith("<#", this.at)) {
      this.skipTo("#>", 2);
      return true;
    }
    if (this.text.startsWith("${", this.at)) {
      const end = this.text.indexOf("}", this.at);
      this.add(this.text.slice(this.at, end < 0 ? undefined : end + 1));
      return true;
    }
    const heredoc =
      powershell || this.text.startsWith("<<<", this.at) ? null : HEREDOC.exec(this.text.slice(this.at, this.at + 200));
    if (heredoc) {
      this.endWord();
      this.heredocs.push({ end: heredoc[3] ?? "", tabs: heredoc[1] === "-" });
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
      this.endCommand();
      this.at += 1;
    } else if (c === "$" && next === "(") {
      this.endCommand();
      this.at += 2;
    } else {
      return false;
    }
    return true;
  }

  private ampersand(next: string): boolean {
    // `2>&1` and `&> file` send output somewhere. They don't end the command.
    if (this.text.charAt(this.at - 1) === ">" || next === ">") return false;
    this.endCommand();
    this.at += next === "&" ? 2 : 1;
    return true;
  }

  private isBlockEdge(c: string, next: string): boolean {
    if (this.shell === "powershell") return c === "{" || c === "}";
    return c === "`" || (this.word === undefined && ((c === "{" && SPACE.test(next)) || c === "}"));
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
    const start =
      this.shell === "powershell" ? /^@(['"])[ \t]*\r?\n/.exec(this.text.slice(this.at, this.at + 200)) : null;
    if (!start) return false;
    const end = this.text.indexOf(`\n${start[1]}@`, this.at + start[0].length - 1);
    this.word = this.word ?? "";
    this.at = end < 0 ? this.text.length : end + 3;
    return true;
  }

  private quoted(quote: string): boolean {
    const escaper = this.shell === "powershell" ? "`" : "\\";
    let i = this.at + 1;
    let value = "";
    for (;;) {
      const c = this.text.charAt(i);
      if (c === "") return false;
      if (c === quote) {
        if (this.shell !== "powershell" || this.text.charAt(i + 1) !== quote) break;
        i += 1;
      } else if (c === escaper && quote === '"' && (escaper === "`" || /["\\$`\n]/.test(this.text.charAt(i + 1)))) {
        i += 1;
      }
      value += this.text.charAt(i);
      i += 1;
    }
    this.word = (this.word ?? "") + value;
    this.at = i + 1;
    return true;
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
    if (this.pipeline.length > 0) this.commands.push(this.pipeline);
    this.pipeline = [];
  }
}

export function split(text: string, shell: Shell): Commands {
  return new Splitter(text, shell).run();
}
