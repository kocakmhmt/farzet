"""Is a recorded claim still in the code?"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, Optional, Set

from ._store import Assumption, clean

_JS = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx")
_JS_CALL = re.compile(r"\b(?:farzet|assume)\s*\(\s*(?:(['\"`])((?:(?!\1)[^\\\n])*)\1\s*[,)])?")
_JS_ALIAS = re.compile(r"\b(?:farzet|assume)\s+as\b")


class Source:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.cache: Dict[str, Optional[Set[str]]] = {}

    def is_gone(self, item: Assumption) -> bool:
        """True only when we are sure the claim was removed."""
        if item.file not in self.cache:
            self.cache[item.file] = self._claims(item.file)
        claims = self.cache[item.file]
        return claims is not None and item.claim not in claims

    def _claims(self, file: str) -> Optional[Set[str]]:
        if "://" in file:
            return None  # a bundler's name for a file, not a path
        path = self.root / file  # an absolute file replaces the root
        try:
            if path.suffix in _JS:
                return _js_claims(path.read_text(encoding="utf-8"))
            tree = ast.parse(path.read_bytes())
        except FileNotFoundError:
            return None if Path(file).is_absolute() or file.startswith("<") else set()
        except (OSError, SyntaxError, ValueError):
            return None
        claims: Set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                claims.add(clean(node.value))
            elif isinstance(node, ast.JoinedStr):
                return None  # a claim may be built at run time, so we cannot tell
        return claims


def _js_claims(text: str) -> Optional[Set[str]]:
    """The claims in a JavaScript file, or None if any is not a plain string."""
    claims: Set[str] = set()
    for quote, claim in _JS_CALL.findall(text):
        if not quote or (quote == "`" and "${" in claim):
            return None
        claims.add(clean(claim))
    return None if _JS_ALIAS.search(text) else claims
