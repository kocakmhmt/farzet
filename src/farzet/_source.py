"""Is a recorded claim still in the code?"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, Optional, Set

from ._core import clean
from ._store import Assumption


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
        path = self.root / file  # an absolute file replaces the root
        try:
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
