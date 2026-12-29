"""The function you call, and the in-memory counters behind it."""

from __future__ import annotations

import atexit
import os
import sqlite3
import sys
import threading
import time
import warnings
from pathlib import Path
from typing import Any, Dict, Optional, Set, Tuple

from . import _store
from ._store import Assumption

FLUSH_SECONDS = 5.0
MAX_CLAIMS = 2000
MAX_TEXT = 200

_Key = Tuple[str, str]


class AssumptionBroken(AssertionError):
    """Raised for a broken assumption, in strict mode only."""


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def clean(text: object) -> str:
    """One line, bounded length: safe to print in a report."""
    line = "".join(c if c.isprintable() else " " for c in str(text))
    line = " ".join(line.split())
    return line if len(line) <= MAX_TEXT else line[: MAX_TEXT - 1] + "…"


class _Recorder:
    def __init__(self) -> None:
        self.enabled = not _env_flag("FARZET_OFF")
        self.strict = _env_flag("FARZET_STRICT")
        self.examples = _env_flag("FARZET_EXAMPLES")
        self.root: Optional[Path] = None
        self.folder: Optional[Path] = None
        self.reset()

    def reset(self) -> None:
        # Reentrant, because a signal handler may call farzet() mid-call.
        self.lock = threading.RLock()
        self.flush_lock = threading.RLock()
        self.pending: Dict[_Key, Assumption] = {}
        self.known: Set[_Key] = set()
        self.broken: Set[_Key] = set()
        self.next_flush = time.monotonic() + FLUSH_SECONDS
        self.exit_pid: Optional[int] = None
        self.warned = False

    def locate(self) -> Path:
        if self.root is None:
            self.root = _store.find_root()
        if self.folder is None:
            self.folder = _store.data_dir(self.root)
        return self.folder

    def record(
        self,
        frame: Any,
        claim: object,
        ok: bool,
        error: Optional[Exception],
        because: Optional[str],
        example: object,
    ) -> None:
        code = frame.f_code
        key = (code.co_filename, claim if type(claim) is str else str(claim))
        now = time.time()
        with self.lock:
            if self.exit_pid != os.getpid():
                self.exit_pid = os.getpid()
                self.locate()
                _flush_when_worker_exits()
            if key not in self.known:
                if len(self.known) >= MAX_CLAIMS:
                    self.warn_full()
                    return
                self.known.add(key)
            item = self.pending.get(key)
            if item is None:
                item = Assumption(
                    self.relative(key[0]), clean(key[1]), frame.f_lineno, code.co_name,
                    first_checked=now,
                )
                self.pending[key] = item
            item.checks += 1
            item.last_checked = now
            if because is not None:
                item.because = clean(because)
            if not ok:
                item.broken += 1
                item.line, item.function = frame.f_lineno, code.co_name
                item.last_broken = now
                if item.first_broken is None:
                    item.first_broken = now
                if error is not None:
                    item.errors += 1
                    item.last_error = type(error).__name__
                if example is not None and self.examples:
                    item.examples.append(clean(repr(example)))
                    del item.examples[: -_store.MAX_EXAMPLES]
            first_break = not ok and key not in self.broken
            if first_break:
                self.broken.add(key)
        if first_break or time.monotonic() >= self.next_flush:
            self.flush(timeout=0.25)

    def relative(self, filename: str) -> str:
        path = Path(os.path.realpath(filename))
        try:
            return path.relative_to(self.root or path).as_posix()
        except ValueError:
            return path.as_posix()

    def warn_full(self) -> None:
        if not self.warned:
            self.warned = True
            warnings.warn(
                f"farzet: more than {MAX_CLAIMS} different claims, ignoring new ones. "
                "Use a fixed string as the claim and pass values with example=.",
                RuntimeWarning,
                stacklevel=4,
            )

    def flush(self, timeout: float) -> bool:
        with self.flush_lock:
            with self.lock:
                self.next_flush = time.monotonic() + FLUSH_SECONDS
                batch, self.pending = self.pending, {}
            if not batch:
                return True
            try:
                _store.write(self.locate(), batch.values(), timeout)
                return True
            except (sqlite3.Error, OSError, ValueError):
                with self.lock:
                    for key, old in batch.items():
                        new = self.pending.get(key)
                        self.pending[key] = _merge(old, new) if new else old
                return False


def _merge(old: Assumption, new: Assumption) -> Assumption:
    latest = new if new.broken or not old.broken else old
    return Assumption(
        old.file, old.claim, latest.line, latest.function,
        because=new.because or old.because,
        checks=old.checks + new.checks,
        broken=old.broken + new.broken,
        errors=old.errors + new.errors,
        last_error=new.last_error or old.last_error,
        first_checked=old.first_checked,
        last_checked=new.last_checked,
        first_broken=old.first_broken or new.first_broken,
        last_broken=new.last_broken or old.last_broken,
        examples=(old.examples + new.examples)[-_store.MAX_EXAMPLES:],
    )


_recorder = _Recorder()


def _flush_at_exit() -> None:
    _recorder.flush(timeout=2.0)


def _flush_when_worker_exits() -> None:
    """multiprocessing workers skip atexit, so use their own exit hook."""
    process = sys.modules.get("multiprocessing.process")
    if process is None or process.parent_process() is None:
        return
    from multiprocessing import util

    util.Finalize(None, _flush_at_exit, exitpriority=0)


atexit.register(_flush_at_exit)
if hasattr(os, "register_at_fork"):
    # The parent still holds these counts; a child starts from zero.
    os.register_at_fork(after_in_child=_recorder.reset)


def farzet(
    claim: str,
    holds: object,
    *,
    because: Optional[str] = None,
    example: object = None,
) -> bool:
    """Record whether an assumption holds right now, and return the answer.

    claim:   the assumption as a fixed sentence, e.g. "every user has an email".
    holds:   the check. Pass a lambda if evaluating the check could itself raise.
    because: why you believed it.
    example: a value to keep when the claim breaks. Ignored unless enabled.

    Never raises, unless strict mode is on.
    """
    error: Optional[Exception] = None
    try:
        if getattr(holds, "__name__", None) == "<lambda>":
            holds = holds()  # type: ignore[operator]
        ok = bool(holds)
    except Exception as exc:
        ok, error = False, exc
    if _recorder.enabled:
        try:
            _recorder.record(sys._getframe(1), claim, ok, error, because, example)
        except Exception:
            pass  # bookkeeping must never break the host program
        if not ok and _recorder.strict:
            raise AssumptionBroken(claim) from error
    return ok


assume = farzet


def flush() -> bool:
    """Write counts to disk now. Returns False if that was not possible."""
    return _recorder.flush(timeout=2.0)


def configure(
    *,
    root: Optional[os.PathLike[str]] = None,
    enabled: Optional[bool] = None,
    strict: Optional[bool] = None,
    examples: Optional[bool] = None,
) -> None:
    """Override the environment settings from code."""
    if root is not None:
        flush()
        _recorder.root = Path(os.path.realpath(root))
        _recorder.folder = _store.data_dir(_recorder.root)
    if enabled is not None:
        _recorder.enabled = enabled
    if strict is not None:
        _recorder.strict = strict
    if examples is not None:
        _recorder.examples = examples
