"""`farzet demo`: a guess that passes its test and breaks on real data."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Dict, Optional

from . import _core
from ._core import _Recorder, configure, farzet, flush


def sign_up(user: Dict[str, Optional[str]]) -> str:
    if not farzet(
        "every user has an email",
        user["email"] is not None,
        because="the signup form requires it",
        example=user["via"],
    ):
        return "skipped"
    farzet("names are never empty", user["name"] != "")
    return "welcome mail sent"


def run() -> str:
    from .cli import render_report

    print("An agent wrote sign_up() and guessed that every user has an email.")
    print("Its test passes:", sign_up({"name": "Ada", "email": "ada@example.com", "via": "form"}))
    print("Now 411 real users arrive, and some of them signed up by phone...\n")
    for n in range(411):
        by_phone = n % 47 == 5
        sign_up({
            "name": f"user{n}",
            "email": None if by_phone else f"user{n}@example.com",
            "via": "phone" if by_phone else "form",
        })
    flush()
    root = _core._recorder.root
    folder = _core._recorder.folder
    assert root is not None and folder is not None
    return render_report(folder, root)


def main() -> None:
    saved = _core._recorder
    with tempfile.TemporaryDirectory() as tmp:
        _core._recorder = _Recorder()
        try:
            _core._recorder.folder = Path(tmp) / ".farzet"
            _core._recorder.root = Path(__file__).resolve().parent.parent
            configure(enabled=True, strict=False, examples=True)
            print(run())
        finally:
            _core._recorder = saved
