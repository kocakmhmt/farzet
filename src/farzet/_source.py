"""Is a recorded claim still in the code?"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, Optional, Set, Tuple, Union

from ._store import Assumption
from ._text import clean
from ._watch import Watch

_JS = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx")
_JS_CALL = r"\b(?:%s)\s*\(\s*(?:(['\"`])((?:(?!\1)[^\\\n])*)\1\s*[,)])?"
_JS_ALIAS = r"\b(?:%s)\s+as\b"


class Source:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.cache: Dict[Tuple[str, str], Optional[Set[str]]] = {}

    def is_gone(self, item: Union[Assumption, Watch]) -> bool:
        """True only when we are sure the claim was removed."""
        names = "watch" if isinstance(item, Watch) else "farzet|assume"
        key = (item.file, names)
        if key not in self.cache:
            self.cache[key] = self._claims(*key)
        claims = self.cache[key]
        return claims is not None and item.claim not in claims

    def _claims(self, file: str, names: str) -> Optional[Set[str]]:
        if "://" in file:
            return None  # a bundler's name for a file, not a path
        path = self.root / file  # an absolute file replaces the root
        try:
            if path.suffix in _JS:
                return _js_claims(path.read_text(encoding="utf-8"), names)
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


def _js_claims(text: str, names: str) -> Optional[Set[str]]:
    """The claims in a JavaScript file, or None if any is not a plain string."""
    claims: Set[str] = set()
    for quote, claim in re.findall(_JS_CALL % names, text):
        if not quote or (quote == "`" and "${" in claim):
            return None
        claims.add(clean(claim))
    return None if re.search(_JS_ALIAS % names, text) else claims
