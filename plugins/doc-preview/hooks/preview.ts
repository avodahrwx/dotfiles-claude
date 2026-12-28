/** Finds out which files are specs or plans, and how to open them. */

export type Opener = { argv: string[]; env?: Record<string, string> };

export function isDoc(path: string): boolean {
  return /\.md$/i.test(path) && /(^|[\\/])(specs|plans)[\\/]|-design\.md$/i.test(path);
}

// The names arrive as variables, so nothing in them can run as a command.
const WINDOWS = `$ErrorActionPreference = 'Stop'
$app = $env:DOC_PREVIEW_APP
if (-not $app) {
  $app = "$env:LOCALAPPDATA\\Programs\\Typora\\Typora.exe", "$env:ProgramFiles\\Typora\\Typora.exe" |
    Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if ($app) { Start-Process -FilePath $app -ArgumentList ('"{0}"' -f $env:DOC_PREVIEW_FILE) }
else { Invoke-Item -LiteralPath $env:DOC_PREVIEW_FILE }`;

/** Starts the app in a session of its own, so that it stays open when Claude Code ends. */
const LINUX = 'command -v "$1" >/dev/null || exit 1; setsid "$@" >/dev/null 2>&1 &';

/** Returns the commands to try, in order, until one works. */
export function openers(file: string, platform: string, program: string): Opener[] {
  if (platform === "windows") {
    return [
      {
        argv: ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", WINDOWS],
        env: { DOC_PREVIEW_APP: program, DOC_PREVIEW_FILE: file },
      },
    ];
  }
  const isMac = platform === "macos";
  const withApp = (app: string) => (isMac ? ["open", "-a", app, file] : ["sh", "-c", LINUX, "sh", app, file]);
  if (program !== "") return [{ argv: withApp(program) }];
  return [{ argv: withApp("Typora") }, { argv: isMac ? ["open", file] : withApp("xdg-open") }].map((o) =>
    isMac ? o : { argv: o.argv.map((word) => (word === "Typora" ? "typora" : word)) },
  );
}
