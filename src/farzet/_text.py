"""Text that is safe to print."""

MAX_TEXT = 200


def clean(text: object) -> str:
    """One line, bounded length: safe to print in a report."""
    line = "".join(c if c.isprintable() else " " for c in str(text))
    line = " ".join(line.split())
    return line if len(line) <= MAX_TEXT else line[: MAX_TEXT - 1] + "…"
