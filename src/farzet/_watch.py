"""What the rows of a dataset look like, and how later rows differ.

A profile is a set of counts, so two of them add up. The first rows seen are the
baseline: what the author of the code could know. Everything after is compared with it.
js/watch.js does the same and shares the files.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterator, List, Mapping, Optional, Tuple

from ._text import clean

BASELINE_ROWS = 100  # the baseline is the first run, up to this many rows
ENOUGH_ROWS = 5  # fewer than this say nothing, so the next run still adds to them
MAX_FIELDS = 100
MAX_VALUES = 20
MAX_DEPTH = 3
GROUP_ABOVE = 2  # differences of one sort that get a line each

_NUMBER = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")
_PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,39}")


@dataclass
class Field:
    kinds: Dict[str, int] = field(default_factory=dict)  # empty ones are not counted
    negative: int = 0
    values: Optional[Dict[str, int]] = field(default_factory=dict)  # None: too many

    @property
    def filled(self) -> int:
        return sum(self.kinds.values())


@dataclass
class Profile:
    rows: int = 0
    wide: bool = False  # some fields were left out
    fields: Dict[str, Field] = field(default_factory=dict)

    def add(self, row: object) -> None:
        self.rows += 1
        for name, value in _pairs(row, "", 1):
            kind, text = _kind(value)
            known = self.fields.get(name)
            if known is None:
                if len(self.fields) >= MAX_FIELDS:
                    self.wide = True
                    continue
                known = self.fields[name] = Field()
            if not kind:
                continue
            known.kinds[kind] = known.kinds.get(kind, 0) + 1
            if kind == "number" and text[0] == "-" and float(text) < 0:
                known.negative += 1
            if known.values is not None:
                known.values[text] = known.values.get(text, 0) + 1
                if len(known.values) > MAX_VALUES:
                    known.values = None

    def hashed(self) -> Profile:
        """The form that is stored: no values, only short hashes of them."""
        fields: Dict[str, Field] = {}
        for name, f in self.fields.items():
            values = None if f.values is None else _sum(
                {}, {hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:8]: n
                     for text, n in f.values.items()})
            added = Field(dict(f.kinds), f.negative, values)
            name = clean(name)
            fields[name] = _add_field(fields[name], added) if name in fields else added
        return Profile(self.rows, self.wide, fields)

    def __add__(self, other: Profile) -> Profile:
        fields = dict(self.fields)
        wide = self.wide or other.wide
        for name, f in other.fields.items():
            if name in fields:
                fields[name] = _add_field(fields[name], f)
            elif len(fields) < MAX_FIELDS:
                fields[name] = f
            else:
                wide = True
        return Profile(self.rows + other.rows, wide, fields)


def _sum(a: Dict[str, int], b: Dict[str, int]) -> Dict[str, int]:
    return {key: a.get(key, 0) + b.get(key, 0) for key in (*a, *(k for k in b if k not in a))}


def _add_field(a: Field, b: Field) -> Field:
    values = None if a.values is None or b.values is None else _sum(a.values, b.values)
    if values is not None and len(values) > MAX_VALUES:
        values = None
    return Field(_sum(a.kinds, b.kinds), a.negative + b.negative, values)


def is_record(value: object) -> bool:
    """One row, rather than many."""
    return isinstance(value, Mapping) or hasattr(value, "_asdict")


def _pairs(row: Any, prefix: str, depth: int) -> Iterator[Tuple[str, object]]:
    if hasattr(row, "_asdict"):
        row = row._asdict()
    elif not isinstance(row, Mapping):
        if isinstance(row, (list, tuple)):
            row = {f"column {n}": value for n, value in enumerate(row, 1)}
        elif hasattr(row, "keys"):  # sqlite3.Row
            row = {key: row[key] for key in row.keys()}
        elif hasattr(row, "__dict__"):
            row = {k: v for k, v in vars(row).items() if not k.startswith("_")}
        else:
            row = {"value": row}
    for key, value in row.items():
        if type(value) is str and type(key) is str:  # the common case, kept fast
            yield prefix + key, value
        elif isinstance(value, Mapping) and value and depth < MAX_DEPTH:
            yield from _pairs(value, f"{prefix}{key}.", depth + 1)
        else:
            yield f"{prefix}{key}", value


def _kind(value: object) -> Tuple[str, str]:
    """What sort of value it is, and its text. The sort is "" for an empty one."""
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return "", ""
        if text[0] not in "+-.0123456789":  # fast, and not true of any number
            return "text", text[:200]
        return ("number" if _NUMBER.fullmatch(text) else "text"), text[:200]
    if value is None or value != value:  # NaN is not equal to itself
        return "", ""
    if isinstance(value, bool):
        return "boolean", str(value)
    if isinstance(value, (int, float, Decimal)):
        return "number", str(value)
    if isinstance(value, date):
        return "date", str(value)
    if isinstance(value, (list, tuple, set, frozenset, dict)):
        kind = "object" if isinstance(value, dict) else "list"
        return (kind, kind) if value else ("", "")
    return "object", "object"


@dataclass
class Watch:
    file: str
    claim: str  # the name given to watch()
    line: int
    function: str
    run: str = ""  # the last run that added to the baseline
    first_seen: float = 0.0
    last_seen: float = 0.0
    baseline: Profile = field(default_factory=Profile)
    rest: Profile = field(default_factory=Profile)
    seen_in: List[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        key = f"{self.file}\0{self.claim}\0watch".encode("utf-8", "replace")
        return hashlib.sha256(key).hexdigest()[:8]

    def merge(self, new: Watch) -> Watch:
        """Add a later record. Its first rows only extend a baseline still being made."""
        learning = self.baseline.rows < ENOUGH_ROWS or (self.run != "" and self.run == new.run)
        return replace(
            new,
            run=new.run if learning else self.run,
            first_seen=min(self.first_seen, new.first_seen),
            last_seen=max(self.last_seen, new.last_seen),
            baseline=self.baseline + new.baseline if learning else self.baseline,
            rest=self.rest + new.rest if learning else self.rest + new.baseline + new.rest,
            seen_in=self.seen_in + [n for n in new.seen_in if n not in self.seen_in],
        )

    def accepted(self) -> Watch:
        """Everything seen so far is now expected."""
        return replace(self, run="", baseline=self.baseline + self.rest, rest=Profile(),
                       seen_in=[])

    def differences(self) -> List[str]:
        """How later rows differ from the first ones."""
        first, rest = self.baseline, self.rest
        if first.rows < ENOUGH_ROWS or not rest.rows:
            return []
        found: Dict[str, List[Tuple[str, int]]] = {sort: [] for sort in _SORTS}
        # Fields with text come first: they tell what a row is, numbers vary by nature.
        for name, before in sorted(first.fields.items(), key=lambda f: "text" not in f[1].kinds):
            now = rest.fields.get(name)
            if now is None:
                if rest.wide:
                    continue
                now = Field()
            for sort, n in _compare(first, before, rest, now):
                found[sort].append((name, n))
        if not first.wide:
            found["added"] = [(name, f.filled) for name, f in rest.fields.items()
                              if f.kinds and name not in first.fields]
        single: List[Tuple[int, str]] = []
        grouped: List[str] = []
        for sort, (one, many) in _SORTS.items():
            names = [name for name, _ in found[sort]]
            if one and len(names) <= GROUP_ABOVE:
                single.extend((n, f'"{name}" {one} {n}') for name, n in found[sort])
            elif names:
                grouped.append(f"{_fields(len(names))} {many}{_such_as(names)}")
        return [text for _, text in sorted(single, key=lambda pair: pair[0])] + grouped

    def to_json(self) -> Dict[str, Any]:
        row = asdict(self)
        del row["seen_in"]
        return row


# Each sort of difference: the text for one field, and for several.
_SORTS = {
    "empty": ("is empty in", "empty in some"),
    "not a number": ("is not a number in", "not a number in some"),
    "type": ("has another type in", "with another type in some"),
    "negative": ("is negative in", "negative in some"),
    "values": ("has new values in", "with new values in some"),
    "added": ("", "not in the first rows"),
    "varied": ("", "with few values before, many now"),
    "filled": ("was always empty, now filled in", "always empty before, filled now"),
}


def _fields(n: int) -> str:
    return "1 field" if n == 1 else f"{n} fields"


def _such_as(names: List[str]) -> str:
    # Names that were not in the first rows may come from a stranger, so only plain ones.
    plain = [f'"{name}"' for name in names if _PLAIN_NAME.fullmatch(name)][:3]
    if not plain:
        return ""
    return (": " if len(plain) == len(names) else ", such as ") + ", ".join(plain)


def _compare(first: Profile, before: Field, rest: Profile, now: Field) -> Iterator[Tuple[str, int]]:
    if not before.kinds:
        if now.kinds:
            yield "filled", now.filled
        return
    empty = rest.rows - now.filled
    if before.filled == first.rows and empty > 0:
        yield "empty", empty
    other = sum(n for kind, n in now.kinds.items() if kind not in before.kinds)
    if set(before.kinds) == {"number"} and other:
        yield "not a number", other
        return
    if set(before.kinds) == {"text"}:
        other -= now.kinds.get("number", 0)  # a name can look like a number
    if other > 0:
        yield "type", other
    if before.kinds.get("number") and not before.negative and now.negative:
        yield "negative", now.negative
    # Few values, each seen often enough that a new one means something. Numbers vary
    # by nature, so for them only a constant counts.
    if before.values is None or before.filled < ENOUGH_ROWS * len(before.values):
        return
    if "number" in before.kinds and len(before.values) > 1:
        return
    if now.values is None:
        yield "varied", now.filled
        return
    new = sum(n for value, n in now.values.items() if value not in before.values)
    if new:
        yield "values", new


def parse(rows: object) -> List[Watch]:
    """Read stored watches, trusting nothing in them. Raises ValueError."""
    try:
        return [_parse_watch(row) for row in (rows or [])]  # type: ignore[attr-defined]
    except (AttributeError, KeyError, OverflowError, TypeError) as exc:
        raise ValueError("not a complete farzet summary") from exc


def _parse_watch(row: Dict[str, Any]) -> Watch:
    return Watch(
        clean(row["file"]), clean(row["claim"]), int(row["line"]), clean(row["function"]),
        run=clean(row["run"]),
        first_seen=float(row["first_seen"]), last_seen=float(row["last_seen"]),
        baseline=_parse_profile(row["baseline"]), rest=_parse_profile(row["rest"]),
    )


def _parse_profile(row: Dict[str, Any]) -> Profile:
    fields = {}
    for name, f in list(row["fields"].items())[:MAX_FIELDS]:
        values = f["values"]
        fields[clean(name)] = Field(
            {clean(kind): int(n) for kind, n in f["kinds"].items()},
            int(f["negative"]),
            None if values is None else {clean(v): int(n) for v, n in values.items()},
        )
    return Profile(int(row["rows"]), bool(row["wide"]), fields)
