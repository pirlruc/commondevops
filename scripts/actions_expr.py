"""Evaluate the subset of GitHub Actions expressions that the workflows here use.

Supported: literals, contexts, ``!``, ``==``, ``!=``, ``&&``, ``||``, parentheses,
and the functions in ``FUNCTIONS``. Anything else raises ``ExpressionError``, so a
local run never guesses.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any

from actions_tokens import ExpressionError, Tokens

_WORDS = {"true": True, "false": False, "null": None}


def text_of(value: Any) -> str:
    """Return a value the way Actions prints it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    return json.dumps(value) if isinstance(value, dict | list) else str(value)


def _format(template: str, *values: Any) -> str:
    """Return ``format(template, ...)``."""
    return re.sub(r"\{(\d+)\}", lambda found: text_of(values[int(found.group(1))]), template)


FUNCTIONS: dict[str, Callable[..., Any]] = {
    "always": lambda: True,
    "success": lambda: True,
    "failure": lambda: False,
    "cancelled": lambda: False,
    "format": _format,
    "toJSON": lambda value: json.dumps(value, indent=2),
    "fromJSON": json.loads,
    # GitHub compares case-insensitively.
    "startsWith": lambda text, prefix: text_of(text).lower().startswith(text_of(prefix).lower()),
}


def _equal(left: Any, right: Any) -> bool:
    """Compare as Actions does: text without case, and null as empty text."""
    return text_of(left).lower() == text_of(right).lower()


# From the weakest to the strongest. The last level is a single value.
_LEVELS: tuple[dict[str, Callable[[Any, Any], Any]], ...] = (
    {"||": lambda left, right: left or right},
    {"&&": lambda left, right: left and right},
    {"==": _equal, "!=": lambda left, right: not _equal(left, right)},
)


class _Evaluator:
    """Recursive descent over the tokens of one expression."""

    def __init__(self, source: str, contexts: Mapping[str, Any]) -> None:
        """Keep the tokens and the contexts."""
        self.contexts = contexts
        self.tokens = Tokens(source)

    def level(self, number: int = 0) -> Any:
        """Evaluate the operators of one level and of every stronger one."""
        if number == len(_LEVELS):
            return self.single()
        value = self.level(number + 1)
        while self.tokens.peek() in _LEVELS[number]:
            operator = _LEVELS[number][self.tokens.take()[1]]
            value = operator(value, self.level(number + 1))
        return value

    def single(self) -> Any:
        """Evaluate a literal, a context value, a call, ``!a``, or ``(a)``."""
        kind, token = self.tokens.take()
        if kind == "sign":
            return self.signed(token)
        if kind == "text":
            return token[1:-1].replace("''", "'")
        if kind == "number":
            return float(token) if "." in token else int(token)
        return self.call(token) if self.tokens.peek() == "(" else self.lookup(token)

    def signed(self, token: str) -> Any:
        """Evaluate ``!a`` or ``(a)``."""
        if token == "!":
            return not self.single()
        if token != "(":
            raise ExpressionError(f"unexpected {token}")
        value = self.level()
        self.tokens.take(")")
        return value

    def call(self, name: str) -> Any:
        """Call one of ``FUNCTIONS``."""
        if name not in FUNCTIONS:
            raise ExpressionError(f"function {name} is not supported")
        self.tokens.take("(")
        values: list[Any] = []
        while self.tokens.peek() != ")":
            values.append(self.level())
            if self.tokens.peek() != ")":
                self.tokens.take(",")
        self.tokens.take(")")
        return FUNCTIONS[name](*values)

    def lookup(self, name: str) -> Any:
        """Read a context value. A missing key is null, a missing context is an error."""
        if name in _WORDS:
            return _WORDS[name]
        head, *rest = name.split(".")
        if head not in self.contexts:
            raise ExpressionError(f"context {head} is not available")
        value: Any = self.contexts[head]
        for key in rest:
            value = value.get(key) if isinstance(value, Mapping) else None
        return value


def evaluate(source: str, contexts: Mapping[str, Any]) -> Any:
    """Return the value of one expression without its ``${{ }}``."""
    evaluator = _Evaluator(source, contexts)
    value = evaluator.level()
    evaluator.tokens.finish()
    return value
