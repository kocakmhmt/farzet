"""The `farzet` command."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import List, Optional

from . import __version__, _store
from ._source import Source
from ._store import Assumption

CONTEXT_LIMIT = 10


def _day(stamp: Optional[float]) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(stamp))


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _where(a: Assumption) -> str:
    return f"{a.file}:{a.line}" + (f" in {a.function}" if a.function else "")


def render_report(folder: Path, root: Path, broken_only: bool = False) -> str:
    items = _store.read(folder)
    if not items:
        return "No assumptions recorded yet. Run your program first."
    source = Source(root)
    gone = [a for a in items if source.is_gone(a)]
    live = [a for a in items if a not in gone]
    broken = [a for a in live if a.broken]
    holding = [a for a in live if not a.broken]
    out: List[str] = []
    for a in broken:
        out.append(f"✗ {a.claim}")
        out.append(f"    broken {a.broken} of {_count(a.checks, 'check')}, "
                   f"first {_day(a.first_broken)}, last {_day(a.last_broken)}")
        out.append(f"    {_where(a)}   id {a.id}")
        if a.seen_in:
            out.append(f"    includes counts from: {', '.join(a.seen_in)}")
        if a.because:
            out.append(f"    believed because: {a.because}")
        if a.errors:
            out.append(f"    the check itself raised {a.last_error} "
                       f"({_count(a.errors, 'time')})")
        if a.examples:
            out.append(f"    examples: {', '.join(a.examples)}")
        out.append("")
    if not broken_only:
        for a in holding:
            out.append(f"✓ {a.claim}")
            out.append(f"    held in {_count(a.checks, 'check')}   {a.file}:{a.line}")
            out.append("")
        if gone:
            out.append("No longer in the code (remove with `farzet clear --gone`):")
            out.extend(f"    {a.claim}   {a.file}" for a in gone)
            out.append("")
    out.append(f"{_count(len(live), 'assumption')}, {len(broken)} broken")
    return "\n".join(out)


def render_context(folder: Path, root: Path) -> str:
    """What an agent sees when a session starts. Empty when all is well."""
    source = Source(root)
    broken = [a for a in _store.read(folder) if a.broken and not source.is_gone(a)]
    if not broken:
        return ""
    out = [f"farzet: {_count(len(broken), 'assumption')} in this code turned out to be wrong:"]
    for a in broken[:CONTEXT_LIMIT]:
        out.append(f'- "{a.claim}" broken {a.broken} of {_count(a.checks, "check")}, '
                   f"at {_where(a)} (id {a.id})")
    if len(broken) > CONTEXT_LIMIT:
        out.append(f"- and {len(broken) - CONTEXT_LIMIT} more")
    out.append("Keep this in mind when working on that code, and mention it to the user. "
               "Details: farzet report")
    return "\n".join(out)


def _clear(args: argparse.Namespace, folder: Path, root: Path) -> int:
    if sum((bool(args.ids), args.all, args.gone)) != 1:
        print("Say what to clear: one or more ids, --gone, or --all", file=sys.stderr)
        return 2
    items = _store.read(folder)
    if args.gone:
        source = Source(root)
        items = [a for a in items if source.is_gone(a)]
    elif args.ids:
        unknown = set(args.ids) - {a.id for a in items}
        if unknown:
            print(f"Unknown id: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        items = [a for a in items if a.id in args.ids]
    if items:
        _store.delete(folder, items)
    print(f"Cleared {_count(len(items), 'assumption')}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="farzet", description="Find out which of your code's assumptions are wrong."
    )
    parser.add_argument("--version", action="version", version=f"farzet {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="see it work, in a few seconds")
    commands.add_parser("init", help="teach the coding agents in this project to use farzet")
    report = commands.add_parser("report", help="show recorded assumptions")
    report.add_argument("--broken", action="store_true", help="only the broken ones")
    report.add_argument("--json", action="store_true", help="machine-readable output")
    report.add_argument("--fail", action="store_true", help="exit with 1 if any is broken")
    commands.add_parser("context", help="short summary for an agent; silent when all is well")
    export = commands.add_parser("export", help="write a summary to carry to another machine")
    export.add_argument("file", nargs="?", default="-", help="where to write (default: stdout)")
    export.add_argument("--name", help="what to call this copy, e.g. production")
    export.add_argument("--examples", action="store_true", help="include example values")
    load = commands.add_parser("import", help="take in a summary from another machine")
    load.add_argument("file", help="the exported file, or - for stdin")
    load.add_argument("--under", default="", metavar="FOLDER",
                      help="where that program lives in this project, if not at the top")
    clear = commands.add_parser("clear", help="forget recorded assumptions")
    clear.add_argument("ids", nargs="*", metavar="ID")
    clear.add_argument("--gone", action="store_true", help="those no longer in the code")
    clear.add_argument("--all", action="store_true", help="everything")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    root = _store.find_root()
    folder = _store.data_dir(root)
    try:
        return _run(args, folder, root)
    except (sqlite3.Error, OSError) as exc:
        print(f"farzet: cannot use {folder}: {exc}", file=sys.stderr)
        return 2


def _run(args: argparse.Namespace, folder: Path, root: Path) -> int:
    if args.command == "demo":
        from ._demo import main as demo

        demo()
    elif args.command == "init":
        from ._agents import InitError, init

        try:
            written = init(root)
        except InitError as exc:
            print(f"farzet: {exc}", file=sys.stderr)
            return 2
        print("Wrote:\n" + "\n".join(f"  {name}" for name in written))
    elif args.command == "context":
        text = render_context(folder, root)
        if text:
            print(text)
    elif args.command == "export":
        text = _store.export(folder, args.name, args.examples)
        if args.file == "-":
            print(text, end="")
        else:
            Path(args.file).write_text(text, encoding="utf-8")
    elif args.command == "import":
        try:
            text = (sys.stdin.buffer.read().decode("utf-8") if args.file == "-"
                    else Path(args.file).read_text(encoding="utf-8"))
            name, count = _store.import_(folder, text, args.under)
        except ValueError as exc:
            print(f"farzet: cannot import {args.file}: {exc}", file=sys.stderr)
            return 2
        print(f"Imported {_count(count, 'assumption')} from {name}")
    elif args.command == "clear":
        return _clear(args, folder, root)
    else:
        return _report(args, folder, root)
    return 0


def _report(args: argparse.Namespace, folder: Path, root: Path) -> int:
    source = Source(root)
    if args.json:
        items = [a for a in _store.read(folder) if a.broken or not args.broken]
        print(json.dumps(
            [{"id": a.id, "gone": source.is_gone(a), **dataclasses.asdict(a)} for a in items],
            indent=2, ensure_ascii=False,
        ))
    else:
        print(render_report(folder, root, args.broken))
    if args.fail and any(_is_live_break(a, source) for a in _store.read(folder)):
        return 1
    return 0


def _is_live_break(item: Assumption, source: Source) -> bool:
    return item.broken > 0 and not source.is_gone(item)
