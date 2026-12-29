"""Where assumptions live on disk: one small SQLite file per project."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional

DB_NAME = "farzet.db"
MAX_EXAMPLES = 3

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

    @property
    def id(self) -> str:
        key = f"{self.file}\0{self.claim}".encode("utf-8", "replace")
        return hashlib.sha256(key).hexdigest()[:8]


def find_root(start: Optional[Path] = None) -> Path:
    """The nearest parent that looks like a project, or the start directory itself."""
    start = Path(os.path.realpath(start or os.getcwd()))
    for folder in (start, *start.parents):
        if (folder / ".git").exists() or (folder / "pyproject.toml").exists():
            return folder
    return start


def data_dir(root: Path) -> Path:
    override = os.environ.get("FARZET_DIR")
    return Path(os.path.abspath(override)) if override else root / ".farzet"


def write(folder: Path, batch: Iterable[Assumption], timeout: float) -> None:
    """Add a batch of counts. Raises sqlite3.Error or OSError if it cannot."""
    if not folder.is_dir():
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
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


def read(folder: Path) -> List[Assumption]:
    """Everything recorded so far, most often broken first."""
    path = folder / DB_NAME
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'assumptions'"
        ).fetchone():
            return []
        rows = db.execute(
            "SELECT * FROM assumptions ORDER BY broken DESC, file, line"
        ).fetchall()
    return [Assumption(*(row[:-1] + (json.loads(row[-1]),))) for row in rows]


def delete(folder: Path, items: Iterable[Assumption]) -> None:
    with closing(sqlite3.connect(str(folder / DB_NAME), timeout=5)) as db, db:
        db.executemany(
            "DELETE FROM assumptions WHERE file = ? AND claim = ?",
            [(a.file, a.claim) for a in items],
        )
