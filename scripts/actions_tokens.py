"""Split a GitHub Actions expression into tokens.

The grammar is the part that the workflows in this repository use. Index access
with brackets and the object filter are left out on purpose: a token that is not
known raises an error, and the local run stops with the text it could not read.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(
    r"\s*(?:(?P<text>'(?:[^']|'')*')|(?P<number>\d+(?:\.\d+)?)"
    r"|(?P<name>[A-Za-z_][\w-]*(?:\.[\w*-]+)*)|(?P<sign>\|\||&&|==|!=|[!(),]))"
)


class ExpressionError(ValueError):
    """The expression uses something these modules do not support."""


class Tokens:
    """The tokens of one expression, read from the left."""

    def __init__(self, source: str) -> None:
        """Split the source."""
        self.items: list[tuple[str, str]] = []
        position = 0
        source = source.strip()
        while position < len(source):
            found = _TOKEN.match(source, position)
            if not found or not found.lastgroup:
                raise ExpressionError(f"cannot read {source[position:]!r}")
            self.items.append((found.lastgroup, found.group(found.lastgroup)))
            position = found.end()

    def peek(self) -> str:
        """Return the next token, or an empty string at the end."""
        return self.items[0][1] if self.items else ""

    def take(self, wanted: str = "") -> tuple[str, str]:
        """Consume one token and return its kind and text."""
        if not self.items or (wanted and self.items[0][1] != wanted):
            raise ExpressionError(f"expected {wanted or 'a value'}, found {self.peek() or 'the end'}")
        return self.items.pop(0)

    def finish(self) -> None:
        """Fail when a token is left."""
        if self.items:
            raise ExpressionError(f"unexpected {self.peek()}")
