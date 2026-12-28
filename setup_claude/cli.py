"""The commands of setup-claude.py."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from setup_claude.files import SetupError
from setup_claude.setup import Plan, Setup

PIECES = Path(__file__).resolve().parent.parent / "pieces"


def main(argv: list[str] | None = None) -> int:
    """Run one command and return its exit code."""
    args = _parser().parse_args(argv)
    try:
        setup = Setup(args.claude_dir.expanduser().absolute(), args.pieces, replace=frozenset(args.replace or ()))
        if args.command == "status":
            _say(*setup.status())
            return 0
        plan = setup.remove(args.piece) if args.command == "remove" else setup.plan(args.list.expanduser())
        _show(plan, doing=args.command != "plan")
        if args.command == "apply":
            _say(*(f"Note: {n}" for n in setup.python_problems()))
        if args.command == "remove":
            _say("If your list names it, take it out there too.")
    except (SetupError, OSError) as e:
        print(f"setup-claude: {e}", file=sys.stderr)  # noqa: T201 - this is a command
        return 1
    return 0


def _show(plan: Plan, *, doing: bool) -> None:
    if not any(s.text for s in plan.steps):
        _say("Nothing to change.")
    for step in plan.steps:
        if step.text:
            _say(f"{'' if doing else 'Would '}{step.text if doing else step.text[0].lower() + step.text[1:]}")
        if doing:
            step.run()
    _say(*(f"Note: {n}" for n in dict.fromkeys(plan.notes)))


def _say(*lines: str) -> None:
    for line in lines:
        print(line, flush=True)  # noqa: T201 - this is a command


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="setup-claude.py", description="Sets up Claude Code from a saved list.")
    where = argparse.ArgumentParser(add_help=False)
    default = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    where.add_argument("--claude-dir", type=Path, default=default, help="Claude's folder (default: %(default)s)")
    where.add_argument("--pieces", type=Path, default=PIECES, help=argparse.SUPPRESS)
    where.set_defaults(replace=None)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("plan", "show what would change"), ("apply", "make this computer match the list")):
        command = commands.add_parser(name, help=text, parents=[where])
        command.add_argument("list", type=Path, help="the saved list, a TOML file")
        command.add_argument("--replace", action="append", metavar="SETTING", help="change this existing setting")
    commands.add_parser("status", help="show what's installed and what was edited", parents=[where])
    remove = commands.add_parser("remove", help="take out one piece", parents=[where])
    remove.add_argument("piece")
    return parser
