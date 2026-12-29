"""Where assumptions live on disk.

.farzet/farzet.db      counts from Python programs in this copy of the project
.farzet/js.json        counts from JavaScript programs in this copy
.farzet/watches.json   what watched rows look like, from both languages
.farzet/imported/      one summary per other machine, see `farzet import`
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from . import _watch
from ._text import clean
from ._watch import Watch

DB_NAME = "farzet.db"
JS_NAME = "js.json"
WATCHES_NAME = "watches.json"
MAX_EXAMPLES = 3
FORMAT = 1
STALE_SECONDS = 10

_SCHEMA = """
CREATE TABLE IF NOT EXISTS assumptions (
    file TEXT NOT NULL,
    claim TEXT NOT NULL,
    line INTEGER NOT NULL,
    function TEXT NOT NULL,
    because TEXT,
    checks INTEGER NOT NULL,
    broken INTEGER NOT NULL,
    errors INTEGER NOT NULL,
    last_error TEXT,
    first_checked REAL NOT NULL,
    last_checked REAL NOT NULL,
    first_broken REAL,
    last_broken REAL,
    examples TEXT NOT NULL,
    PRIMARY KEY (file, claim)
)
"""

_UPSERT = """
INSERT INTO assumptions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (file, claim) DO UPDATE SET
    line = CASE WHEN excluded.broken > 0 OR broken = 0 THEN excluded.line ELSE line END,
    function = CASE WHEN excluded.broken > 0 OR broken = 0
        THEN excluded.function ELSE function END,
    because = COALESCE(excluded.because, because),
    checks = checks + excluded.checks,
    broken = broken + excluded.broken,
    errors = errors + excluded.errors,
    last_error = COALESCE(excluded.last_error, last_error),
    first_checked = MIN(first_checked, excluded.first_checked),
    last_checked = MAX(last_checked, excluded.last_checked),
    first_broken = COALESCE(
        MIN(first_broken, excluded.first_broken), first_broken, excluded.first_broken),
    last_broken = COALESCE(
        MAX(last_broken, excluded.last_broken), last_broken, excluded.last_broken),
    examples = excluded.examples
"""


@dataclass
class Assumption:
    file: str
    claim: str
    line: int
    function: str
    because: Optional[str] = None
    checks: int = 0
    broken: int = 0
    errors: int = 0
    last_error: Optional[str] = None
    first_checked: float = 0.0
    last_checked: float = 0.0
    first_broken: Optional[float] = None
    last_broken: Optional[float] = None
    examples: List[str] = field(default_factory=list)
    seen_in: List[str] = field(default_factory=list)  # names of imported summaries

    @property
    def id(self) -> str:
        key = f"{self.file}\0{self.claim}".encode("utf-8", "replace")
        return hashlib.sha256(key).hexdigest()[:8]


def find_root(start: Optional[Path] = None) -> Path:
    """The git repository, else the nearest package, else the start directory itself."""
    start = Path(os.path.realpath(start or os.getcwd()))
    folders = (start, *start.parents)
    for markers in ((".git",), ("pyproject.toml", "package.json")):
        for folder in folders:
            if any((folder / marker).exists() for marker in markers):
                return folder
    return start


def merge(old: Assumption, new: Assumption) -> Assumption:
    """Add up two records of the same claim."""
    latest = new if (new.last_broken or 0) >= (old.last_broken or 0) else old
    return replace(
        latest,
        because=new.because or old.because,
        checks=old.checks + new.checks,
        broken=old.broken + new.broken,
        errors=old.errors + new.errors,
        last_error=new.last_error or old.last_error,
        first_checked=min(old.first_checked, new.first_checked),
        last_checked=max(old.last_checked, new.last_checked),
        first_broken=min(filter(None, (old.first_broken, new.first_broken)), default=None),
        last_broken=latest.last_broken,
        examples=(old.examples + new.examples)[-MAX_EXAMPLES:],
        seen_in=old.seen_in + [name for name in new.seen_in if name not in old.seen_in],
    )


def data_dir(root: Path) -> Path:
    override = os.environ.get("FARZET_DIR")
    return Path(os.path.abspath(override)) if override else root / ".farzet"


def prepare(folder: Path) -> None:
    if not folder.is_dir():
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")


def write(folder: Path, batch: Iterable[Assumption], timeout: float) -> None:
    """Add a batch of counts. Raises sqlite3.Error or OSError if it cannot."""
    prepare(folder)
    with closing(
        sqlite3.connect(str(folder / DB_NAME), timeout=timeout, isolation_level=None)
    ) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute(_SCHEMA)
            for a in batch:
                row = db.execute(
                    "SELECT examples FROM assumptions WHERE file = ? AND claim = ?",
                    (a.file, a.claim),
                ).fetchone()
                examples = (json.loads(row[0]) if row else []) + a.examples
                db.execute(
                    _UPSERT,
                    (
                        a.file, a.claim, a.line, a.function, a.because,
                        a.checks, a.broken, a.errors, a.last_error,
                        a.first_checked, a.last_checked, a.first_broken, a.last_broken,
                        json.dumps(examples[-MAX_EXAMPLES:]),
                    ),
                )
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def _read_db(folder: Path) -> List[Assumption]:
    path = folder / DB_NAME
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'assumptions'"
        ).fetchone():
            return []
        rows = db.execute("SELECT * FROM assumptions").fetchall()
    return [Assumption(*(row[:-1] + (json.loads(row[-1]),))) for row in rows]


def read_local(folder: Path) -> List[Assumption]:
    """What was recorded in this copy of the project."""
    js = folder / JS_NAME
    return _combine([_read_db(folder), _load(js)[1] if js.is_file() else []])


def read(folder: Path) -> List[Assumption]:
    """Everything known, imported summaries included, most often broken first."""
    lists = [read_local(folder)]
    for path in sorted((folder / "imported").glob("*.json")):
        head, items = _load(path)
        lists.append([replace(item, seen_in=[clean(head.get("name"))]) for item in items])
    return sorted(_combine(lists), key=lambda a: (-a.broken, a.file, a.line))


def write_watches(folder: Path, batch: Iterable[Watch], timeout: float) -> None:
    """Add a batch of watched rows. Raises OSError if it cannot."""
    prepare(folder)
    with _lock(folder, timeout):
        _save_watches(folder, combine_watches([*_own_watches(folder), *batch]))


def _own_watches(folder: Path) -> List[Watch]:
    path = folder / WATCHES_NAME
    return _watch.parse(_load(path)[0].get("watches")) if path.is_file() else []


def _save_watches(folder: Path, watches: Iterable[Watch]) -> None:
    _replace(folder / WATCHES_NAME, dump([], watches=[w.to_json() for w in watches]))


def read_watches(folder: Path) -> List[Watch]:
    """Every watch, with imported rows compared to the first ones seen here."""
    watches = _own_watches(folder)
    for path in sorted((folder / "imported").glob("*.json")):
        head, _ = _load(path)
        name = clean(head.get("name"))
        watches += [replace(w, seen_in=[name]) for w in _watch.parse(head.get("watches"))]
    return sorted(combine_watches(watches), key=lambda w: (w.file, w.line))


def combine_watches(watches: Iterable[Watch]) -> List[Watch]:
    found: Dict[Tuple[str, str], Watch] = {}
    for w in watches:
        key = (w.file, w.claim)
        found[key] = found[key].merge(w) if key in found else w
    return list(found.values())


def settle_watches(folder: Path, watches: Iterable[Watch], forget: bool) -> None:
    """Expect what was seen so far from now on, or forget it."""
    chosen = {(w.file, w.claim): w for w in watches}
    if not chosen:
        return
    prepare(folder)
    with _lock(folder, 5):
        own = [w for w in _own_watches(folder) if (w.file, w.claim) not in chosen]
        if not forget:
            own += [w.accepted() for w in chosen.values()]
        _save_watches(folder, own)
    for path in (folder / "imported").glob("*.json"):
        head, items = _load(path)
        kept = [w.to_json() for w in _watch.parse(head.get("watches"))
                if (w.file, w.claim) not in chosen]
        _replace(path, dump(items, id=head["id"], name=head["name"], watches=kept))


def _combine(lists: Iterable[List[Assumption]]) -> List[Assumption]:
    found: Dict[Tuple[str, str], Assumption] = {}
    for items in lists:
        for item in items:
            key = (item.file, item.claim)
            found[key] = merge(found[key], item) if key in found else item
    return list(found.values())


def dump(items: Iterable[Assumption], **head: object) -> str:
    rows = []
    for item in items:
        row = asdict(item)
        del row["seen_in"]
        rows.append(row)
    return json.dumps(
        {"farzet": FORMAT, **head, "assumptions": rows}, indent=1, ensure_ascii=False
    ) + "\n"


def _load(path: Path) -> Tuple[Dict[str, Any], List[Assumption]]:
    try:
        return parse(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise OSError(f"{path.name} is damaged: {exc}") from exc


def parse(text: str) -> Tuple[Dict[str, Any], List[Assumption]]:
    """Read a summary, trusting nothing in it. Raises ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("farzet") != FORMAT:
        raise ValueError("not a farzet summary, or made by a newer version")
    try:
        return data, [_parse_item(row) for row in data["assumptions"]]
    except (AttributeError, KeyError, OverflowError, TypeError) as exc:
        raise ValueError("not a complete farzet summary") from exc


def _parse_item(row: Dict[str, Any]) -> Assumption:
    def text(name: str) -> Optional[str]:
        return None if row.get(name) is None else clean(row[name])

    def when(name: str) -> Optional[float]:
        return None if row.get(name) is None else float(row[name])

    return Assumption(
        clean(row["file"]), clean(row["claim"]), int(row["line"]), clean(row["function"]),
        because=text("because"),
        checks=int(row["checks"]), broken=int(row["broken"]), errors=int(row["errors"]),
        last_error=text("last_error"),
        first_checked=float(row["first_checked"]), last_checked=float(row["last_checked"]),
        first_broken=when("first_broken"), last_broken=when("last_broken"),
        examples=[clean(e) for e in row.get("examples") or []][-MAX_EXAMPLES:],
    )


def export(folder: Path, name: Optional[str], examples: bool) -> str:
    """This copy's counts as text for `farzet import` elsewhere."""
    prepare(folder)
    id_file = folder / "id"
    if not id_file.is_file():
        id_file.write_text(secrets.token_hex(8), encoding="ascii")
    own_id = id_file.read_text(encoding="ascii").strip()
    items = read_local(folder)
    if not examples:
        items = [replace(item, examples=[]) for item in items]
    watches = [w.to_json() for w in _own_watches(folder)]
    return dump(items, id=own_id, name=clean(name or f"copy {own_id[:6]}"), watches=watches)


def import_(folder: Path, text: str, under: str = "") -> Tuple[str, int]:
    """Store a summary, replacing an earlier one from the same copy."""
    head, items = parse(text)
    watches = _watch.parse(head.get("watches"))
    source = str(head.get("id", ""))
    if not re.fullmatch(r"[0-9a-f]{16}", source):
        raise ValueError("not made by `farzet export`")
    prefix = under.replace("\\", "/").strip("/")
    if prefix:
        items = [replace(item, file=f"{prefix}/{item.file}") for item in items]
        watches = [replace(w, file=f"{prefix}/{w.file}") for w in watches]
    name = clean(head.get("name") or source)
    prepare(folder)
    (folder / "imported").mkdir(exist_ok=True)
    text = dump(items, id=source, name=name, watches=[w.to_json() for w in watches])
    _replace(folder / "imported" / f"{source}.json", text)
    return name, len(items) + len(watches)


def _replace(path: Path, text: str) -> None:
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


@contextmanager
def _lock(folder: Path, timeout: float) -> Iterator[None]:
    """The same lock js/store.js takes, so no counts are lost."""
    lock = folder / "js.lock"
    deadline = time.monotonic() + timeout
    while True:
        try:
            lock.mkdir()
            break
        except (FileExistsError, PermissionError) as exc:
            # Windows denies access while another process is removing the folder.
            if isinstance(exc, PermissionError) and os.name != "nt":
                raise
            if _remove_if_stale(lock):
                continue
            if time.monotonic() > deadline:
                raise OSError(f"{lock} is taken") from None
            time.sleep(0.005)
    try:
        yield
    finally:
        lock.rmdir()


def _remove_if_stale(lock: Path) -> bool:
    """Clear a lock left by a killed program."""
    try:
        if time.time() - lock.stat().st_mtime < STALE_SECONDS:
            return False
        dead = lock.with_name(f"{lock.name}.{secrets.token_hex(4)}")
        lock.rename(dead)  # only one process can win this
        dead.rmdir()
        return True
    except OSError:
        return False


def delete(folder: Path, items: Iterable[Assumption]) -> None:
    keys = {(a.file, a.claim) for a in items}
    if (folder / DB_NAME).is_file():
        with closing(sqlite3.connect(str(folder / DB_NAME), timeout=5)) as db, db:
            db.execute(_SCHEMA)
            db.executemany("DELETE FROM assumptions WHERE file = ? AND claim = ?", list(keys))
    if (folder / JS_NAME).is_file():
        with _lock(folder, 5):
            _delete_from(folder / JS_NAME, keys)
    for path in (folder / "imported").glob("*.json"):
        _delete_from(path, keys)


def _delete_from(path: Path, keys: Iterable[Tuple[str, str]]) -> None:
    head, items = _load(path)
    kept = [a for a in items if (a.file, a.claim) not in keys]
    if len(kept) < len(items):
        extra = {k: v for k, v in head.items() if k in ("id", "name", "watches")}
        _replace(path, dump(kept, **extra))
