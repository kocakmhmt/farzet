"""The `farzet` command."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import List, Optional, Union

from . import __version__, _store
from ._source import Source
from ._store import Assumption
from ._watch import Watch

CONTEXT_LIMIT = 10
DIFFERENCES_LIMIT = 8


def _day(stamp: Optional[float]) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(stamp))


def _count(n: int, word: str, plural: str = "") -> str:
    return f"{n} {word}" if n == 1 else f"{n} {plural or word + 's'}"


def _where(a: Union[Assumption, Watch]) -> str:
    return f"{a.file}:{a.line}" + (f" in {a.function}" if a.function else "")


def render_report(folder: Path, root: Path, broken_only: bool = False) -> str:
    items = _store.read(folder)
    watches = _store.read_watches(folder)
    if not items and not watches:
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
    live_watches = [w for w in watches if not source.is_gone(w)]
    gone_watches = [w for w in watches if w not in live_watches]
    changed = [w for w in live_watches if w.differences()]
    for w in changed:
        out.append(f"✗ {w.claim}: later rows differ from the first {w.baseline.rows}")
        out.extend(f"    {text}" for text in w.differences())
        out.append(f"    out of {_count(w.rest.rows, 'later row')}, last {_day(w.last_seen)}")
        out.append(f"    {_where(w)}   id {w.id}")
        if w.seen_in:
            out.append(f"    includes rows from: {', '.join(w.seen_in)}")
        out.append("")
    if not broken_only:
        for w in live_watches:
            if w not in changed:
                out.append(f"✓ {w.claim}")
                out.append(f"    {_count(w.baseline.rows + w.rest.rows, 'row')} watched, "
                           f"nothing unusual   {w.file}:{w.line}")
                out.append("")
        for a in holding:
            out.append(f"✓ {a.claim}")
            out.append(f"    held in {_count(a.checks, 'check')}   {a.file}:{a.line}")
            out.append("")
        if gone or gone_watches:
            out.append("No longer in the code (remove with `farzet clear --gone`):")
            out.extend(f"    {a.claim}   {a.file}" for a in gone)
            out.extend(f"    {w.claim}   {w.file}" for w in gone_watches)
            out.append("")
    total = f"{_count(len(live), 'assumption')}, {len(broken)} broken"
    if live_watches:
        total += f"; {_count(len(live_watches), 'watch', 'watches')}, {len(changed)} changed"
    out.append(total)
    return "\n".join(out)


def render_context(folder: Path, root: Path) -> str:
    """What an agent sees when a session starts. Empty when all is well."""
    source = Source(root)
    broken = [a for a in _store.read(folder) if a.broken and not source.is_gone(a)]
    watches = [w for w in _store.read_watches(folder)
               if w.differences() and not source.is_gone(w)]
    out: List[str] = []
    if broken:
        out.append(f"farzet: {_count(len(broken), 'assumption')} in this code "
                   "turned out to be wrong:")
    for a in broken[:CONTEXT_LIMIT]:
        out.append(f'- "{a.claim}" broken {a.broken} of {_count(a.checks, "check")}, '
                   f"at {_where(a)} (id {a.id})")
    if len(broken) > CONTEXT_LIMIT:
        out.append(f"- and {len(broken) - CONTEXT_LIMIT} more")
    for w in watches[:CONTEXT_LIMIT]:
        out.append(f'farzet: "{w.claim}" read at {_where(w)} no longer look like the first '
                   f"{w.baseline.rows} rows. Of {w.rest.rows} later rows (id {w.id}):")
        differences = w.differences()
        out.extend(f"- {text}" for text in differences[:DIFFERENCES_LIMIT])
        if len(differences) > DIFFERENCES_LIMIT:
            out.append(f"- and {len(differences) - DIFFERENCES_LIMIT} more")
    if watches:
        out.append("Nobody checked whether the code is right for such rows. Look at some of "
                   "them, and at what the code does with them.")
    if not out:
        return ""
    out.append("Keep this in mind when working on that code, and mention it to the user. "
               "Details: farzet report")
    return "\n".join(out)


def _clear(args: argparse.Namespace, folder: Path, root: Path) -> int:
    if sum((bool(args.ids), args.all, args.gone)) != 1:
        print("Say what to clear: one or more ids, --gone, or --all", file=sys.stderr)
        return 2
    items = _store.read(folder)
    watches = _store.read_watches(folder)
    if args.gone:
        source = Source(root)
        items = [a for a in items if source.is_gone(a)]
        watches = [w for w in watches if source.is_gone(w)]
    elif args.ids:
        unknown = set(args.ids) - {a.id for a in items} - {w.id for w in watches}
        if unknown:
            print(f"Unknown id: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        items = [a for a in items if a.id in args.ids]
        watches = [w for w in watches if w.id in args.ids]
    if items:
        _store.delete(folder, items)
    # A watch cleared by id keeps what it saw, so the same rows are not reported again.
    _store.settle_watches(folder, watches, forget=not args.ids)
    print(f"Cleared {_count(len(items) + len(watches), 'assumption')}")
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
        found = [{"id": w.id, "gone": source.is_gone(w), "watch": w.claim, "file": w.file,
                  "line": w.line, "first_rows": w.baseline.rows, "later_rows": w.rest.rows,
                  "differences": w.differences()}
                 for w in _store.read_watches(folder) if w.differences() or not args.broken]
        print(json.dumps(
            [{"id": a.id, "gone": source.is_gone(a), **dataclasses.asdict(a)} for a in items]
            + found,
            indent=2, ensure_ascii=False,
        ))
    else:
        print(render_report(folder, root, args.broken))
    if args.fail and any(_is_live_break(a, source) for a in _store.read(folder)):
        return 1
    return 0


def _is_live_break(item: Assumption, source: Source) -> bool:
    return item.broken > 0 and not source.is_gone(item)
